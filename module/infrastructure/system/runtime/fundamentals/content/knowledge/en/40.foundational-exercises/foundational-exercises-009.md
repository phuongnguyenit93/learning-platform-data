# Testing Missing Dependencies, Missing Permissions, and Quota Exhaustion in an Isolated Environment

A program may run cleanly in development yet fail when missing a library, lacking file access permissions, or hitting a resource limit. These three situations can sometimes produce similar outward symptoms: requests fail, workers stop, or processes refuse to start. Accurate diagnosis requires inducing each fault in a controlled manner, observing evidence at the right runtime layer, and restoring the environment afterward.

This lab constructs three independent scenarios:

1. **Missing dependency:** the application cannot locate or load a required dependency.
2. **Missing permission:** the process has a valid identity yet is denied an operation on a resource.
3. **Quota exhaustion:** the application has used up its granted quota or concurrency capacity, forcing subsequent requests to wait or be rejected.

The objective is not to break the host or trigger real overload. Faults are simulated in a disposable workspace using mock dependencies, test identities/ACLs, and small bounded synthetic quotas. Learners compare before/after states, read error domains, logs, traces, and metrics, and then restore the initial state.

This lesson belongs to **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. Runtime here refers to the runtime of programs and software in general, not tied to one language. Labs can be implemented with any language or tool; the focus is on the behavior of processes, loaders, OS permissions, resource managers, and supervisors.

## 1. Learning Outcomes

After completing this lab, learners can:

- Distinguish dependency missing, dependency incompatible, and permission errors while loading dependencies.
- Distinguish a non-existent file from an existing file the caller lacks permission to access.
- Explain process identity, ownership, ACLs, and effective permissions.
- Distinguish quota exhausted, concurrency limit, queue full, and resource leak.
- Read error details alongside process identity, resolved path, resource name, and operation.
- Use metrics to identify saturated pools/quotas.
- Verify waiting, timeout, rejection, and backpressure behaviors.
- Restore dependencies, permissions, and quotas to baseline state.
- Write an incident report containing evidence and root-cause hypotheses.

## 2. Lab Scope and Safety Principles

Perform all exercises in a disposable environment: a dedicated lab directory, an isolated test container without sensitive mounts, or a learning VM. Never execute fault-injection steps on production, shared hosts, or processes holding real data.

Mandatory boundaries:

- Use mock dependencies or local copies inside the lab directory; never remove system packages.
- Use a non-privileged test account; never alter ACLs on system directories.
- Modify permissions only within your dedicated lab directory and record the initial state.
- Use synthetic quotas or small logical limits; never exhaust host RAM, disk, file descriptors, or connections.
- Never use real secrets, production endpoints, or personal data.
- Keep networking in offline/mock mode when exercises do not require network calls.
- Set timeouts on every wait step and maintain explicit recovery commands/paths.
- Abort the lab if paths or identities do not match the test environment.

If you cannot safely create a separate test identity or ACL, use a mock permission provider. The objective is observing `AccessDenied` semantics, not attempting privilege bypass on a real machine.

## 3. Test Workspace Model

Use a dedicated workspace with this conceptual structure:

~~~text
runtime-fault-lab/
  app/
    launcher
    application-config/
  dependencies/
    available/
    empty/
  data/
    input/
  output/
    allowed/
    restricted/
  reports/
  fixtures/
    dependency-manifest
    permission-policy
    quota-policy
  evidence/
~~~

Purpose:

- `app/`: sample program and lab configuration.
- `dependencies/available/`: available mock dependency.
- `dependencies/empty/`: location intentionally missing the dependency.
- `data/`: non-sensitive input data.
- `output/allowed/`: directory where the test identity has write permission.
- `output/restricted/`: directory where the test identity lacks write permission.
- `fixtures/`: fault-injection configs and synthetic quotas.
- `evidence/`: logs, metric snapshots, and per-run notes.

Actual paths depend on OS. Never use a shared directory such as your home directory or a software installation folder as the lab workspace.

## 4. Preparing a Baseline Before Fault Injection

Run the application with the dependency present, valid permissions, and available quota. Record:

- Build/artifact identity and runtime version.
- OS, architecture, and process identity.
- Redacted command/configuration.
- Resolved dependency path and version.
- Working directory and effective output path.
- Outcome of a successful operation.
- Exit code or operation status.
- Processing duration and resource counts in use.
- Log/trace correlation ID.

The baseline must prove the program works before enabling fault injection. If the baseline fails, stop and fix the lab setup before proceeding.

Example baseline output:

~~~text
run_id: baseline-01
dependency: renderer 2.4 (lab-local)
process_identity: lab-worker
output: allowed/report.txt
permission: write allowed
quota: active=0, max_active=2
operation: completed
result: success
~~~

These values are illustrative. In your actual report, record the exact data observed in your lab.

## 5. Recording Template for Each Run

Each fault test should produce a record containing:

| Field | Content |
| --- | --- |
| Scenario | `dependency-missing` / `permission-denied` / `quota-exhausted` |
| Run ID | Unique identifier for the run |
| Fault injected | Injection mechanism and changed value |
| Expected result | Expected outcome |
| Observed result | Actual outcome |
| Error domain/code | Loader, filesystem, authorization, quota, or application |
| Process identity | User/service identity and process/container |
| Resource | Affected dependency/path/quota |
| Evidence | Logs, traces, metrics, or status |
| Recovery | How the lab was returned to baseline |
| Recovery verified | Verification result after recovery |

Do not record secrets or full environments in evidence. Save only redacted required keys.

~~~mermaid
flowchart TD
    B["Run baseline"] --> F{"Choose one isolated fault"}
    F --> D["Dependency unavailable"]
    F --> P["Permission denied"]
    F --> Q["Quota exhausted"]
    D --> E["Collect evidence"]
    P --> E
    Q --> E
    E --> R["Restore lab state"]
    R --> V["Run baseline again"]
~~~

## 6. Lab A — Missing Dependency

### 6.1. Objective

Create a launch where the application requires the `renderer` dependency, yet the resolver cannot find the package/module in allowed search locations.

This lab helps distinguish:

- Dependency not installed or not packaged.
- Resolver searching the wrong directory.
- Dependency present yet wrong version.
- Dependency present yet ABI/architecture incompatible.
- Dependency rejected due to permissions or integrity policy.

Different causes can yield nearly identical messages, so collect both resolved paths and rejection reasons.

### 6.2. Preparing the Manifest and Mock Dependency

Use a manifest inside the lab workspace:

~~~text
application: sample-report
required_dependency:
  name: renderer
  version: ">= 2.4, < 3.0"
  architecture: current-process
  required: true
search_paths:
  - ./dependencies/available
~~~

Place a mock dependency fixture with matching metadata in `dependencies/available/`. This can be merely a manifest/module stub if the exercise does not need native code execution.

Verify the baseline resolver reports:

~~~text
dependency: renderer
resolved_path: runtime-fault-lab/dependencies/available/renderer
version: 2.4
compatibility: accepted
~~~

Do not download random libraries from the Internet as fixtures. Use lab-controlled stubs or verified sample modules.

### 6.3. Injecting the Missing Dependency Fault

Induce the fault safely using one of these approaches:

- Change the search path in the fixture to point to `dependencies/empty/`.
- Select the `dependency=missing` profile in the test harness.
- Point to an alternate app-local package fixture omitting `renderer`.

Do not rename or delete system libraries. Do not alter machine-wide `PATH` or loader paths. Modify configuration only inside the lab workspace.

Launch the identical operation as the baseline and capture resolver output.

### 6.4. Expected Result

A typical output:

~~~text
run_id: dependency-missing-01
phase: dependency-resolution
dependency: renderer
required_version: >= 2.4, < 3.0
search_path: dependencies/empty
result: not-found
error: DEPENDENCY_NOT_FOUND
operation: not-started
~~~

If the dependency is required, the application should fail startup or reject the operation per contract. It should not silently pick an unrelated library simply because of a similar name.

### 6.5. Distinguishing Not-Found, Incompatible, and Load Failure

| Case | Evidence to look for | Investigation path |
| --- | --- | --- |
| Not found | No candidate in search paths | Package layout, resolver paths, deployment artifact |
| Version incompatible | Candidate exists yet version outside range | Manifest, lock/version policy |
| Architecture mismatch | Candidate architecture differs from process | Binary metadata, target platform |
| ABI/symbol mismatch | Module found yet load/link fails | ABI, exported symbols, dependency chain |
| Permission denied | Candidate exists yet unreadable by process | Identity, ACLs, mount policy |
| Integrity rejected | Invalid hash/signature/provenance | Artifact source, signing policy |

Never lump all of these under "missing library." The resolver locating a file does not mean the loader can successfully load it.

### 6.6. Inspecting Evidence

Collect:

- Dependency name and version requirement.
- Actual search paths after resolving relative paths.
- Candidates inspected and rejection reasons.
- Architecture/ABI if a candidate existed.
- Process identity and file read permissions.
- Failing startup phase or operation phase.
- Exit code/status and error domain.

If logs say only "module load failed," enable appropriate lab diagnostics to pinpoint which loader step failed. Avoid enabling host-wide verbose tracing unnecessarily.

### 6.7. Restoring Lab A

1. Revert the search path config to `dependencies/available/`.
2. Verify the `renderer` fixture version and integrity.
3. Re-run the baseline operation.
4. Confirm the resolver picks the right path.
5. Confirm the operation succeeds.
6. Save both before and after runs in `evidence/`.

Recovery is confirmed only when baseline behavior returns, not merely when an error message vanishes.

## 7. Lab A Extension — Dependency Present Yet Unloadable

After finishing missing dependency, switch the fixture to another case:

- Candidate present with version lower than required.
- Candidate matches version yet mismatches architecture.
- Candidate lacks a symbol/ABI required by the application.
- Candidate rejected by integrity policy.

For each case, document where resolver/loader diagnostics differ. Never use a real system binary to trigger intentional crashes; metadata fixtures or loader mocks suffice for practicing classification.

Questions to answer:

1. Did the resolver locate a candidate?
2. Was the candidate rejected at version, architecture, ABI, or integrity?
3. Did the process begin executing module code?
4. Did the error occur at startup or during lazy-load?
5. Could another implementation serve as a fallback, and is that fallback permitted by policy?

## 8. Lab B — Missing Access Permissions

### 8.1. Objective

Create a syntactically valid file operation that is rejected by OS access control because the process identity lacks necessary permissions.

Distinguish:

- File/directory does not exist.
- Path resolves to an unexpected object.
- Process lacks read/write/traverse permissions.
- Resource blocked by sandbox, mount, or other policy.
- File locked or share mode disallows the operation.

This lab never attempts privilege escalation or ACL bypass. We intentionally run under a restricted test identity.

### 8.2. Preparing Test Identity and Directories

Create or pick a lab-specific identity, such as `lab-worker`. This identity must not belong to administrators/root and must not be used outside the test workspace.

Prepare two directories:

- `output/allowed/`: grants `lab-worker` permission to create files.
- `output/restricted/`: denies write permission to `lab-worker`.

Keep a separate lab-admin account to build the structure and restore ACLs. Record owner, ACLs/effective permissions, and canonical paths beforehand.

If you lack privileges to create a separate OS identity, use a mock permission policy inside the test harness. Never alter permissions on real directories used by other applications.

### 8.3. Positive Control

Before inducing the fault, run under `lab-worker` writing to `output/allowed/`.

Expected result:

~~~text
identity: lab-worker
operation: create output/allowed/report.txt
authorization: allowed
filesystem_result: success
~~~

The positive control proves the process can perform the same operation on an authorized resource. If both `allowed` and `restricted` fail, the issue may lie in path resolution, identity, mount, or lab setup rather than `restricted`'s ACL.

### 8.4. Inducing Permission Denied

Keep executable, input, command, and identity identical. Switch only the target from `output/allowed/` to `output/restricted/`.

Write a single small file inside the lab workspace. Never run recursive permission changes and never modify parent or system directory permissions.

Expected result:

~~~text
identity: lab-worker
operation: create output/restricted/report.txt
authorization: denied
error: ACCESS_DENIED
write_result: failed
~~~

On real OSes, the error may surface as `EACCES`, `EPERM`, access denied, or a corresponding error code. Do not assume all platforms use identical codes.

### 8.5. Analyzing Effective Permissions

When encountering an error, check:

- Under which identity is the process actually running?
- Which group memberships or tokens/privileges does it hold?
- What is the canonical path after resolution?
- Are directory traverse permissions present on every parent directory?
- Are file creation/write permissions granted?
- Does the ACL contain deny rules or inheritance overrides?
- Is there a read-only mount or sandbox policy?
- Is access blocked by a service manager or container policy?

Directory read and traverse permissions differ from file write permissions. A process might list filenames yet fail to read contents, or read files yet fail to create new files in the directory.

### 8.6. Distinguishing Permission Denied from File Not Found

Some systems mask resource existence by returning "not found"-like errors when callers lack permission to know a resource exists. Relative paths or symlinks can also steer a process to the wrong location.

Therefore, never conclude solely from an error string. Compare:

- Canonical paths.
- Identity and access tokens.
- Positive control on the allowed directory.
- ACLs/effective access inspected from the lab-admin account.
- File/directory metadata within authorized scope.
- Mount/sandbox policies and audit events.

Never "retry as a high-privilege account until it works" and treat that as a fix. Grant minimum required permissions to the identity that genuinely needs access.

### 8.7. Restoring Lab B

1. Stop the test process.
2. Confirm no lab file handles remain open.
3. Use the lab-admin account to restore recorded ACLs/permissions.
4. Remove fixture files created in the lab directory unless kept as evidence.
5. Run the positive control on `allowed/`.
6. Optionally run the policy check confirming `restricted/` still denies access.
7. Delete the test identity when no longer needed for labs.

Never wipe directories or reset ACLs broadly on unverified paths. Clean up strictly inside the lab workspace.

## 9. Lab B Extension — Multi-Layer Permissions

An operation can be blocked at multiple layers:

- OS filesystem ACL.
- Read-only container mount.
- User namespace or identity mapping.
- Runtime sandbox.
- Application-level authorization.
- Mandatory access control policy.

Create a test case for each layer via mocks or isolated lab config, and record which layer issued the deny decision. Never disable SELinux/AppArmor, never run privileged containers, and never bypass host policies for exercises.

Questions:

1. Did the request reach the filesystem API?
2. Did application authorization allow it?
3. Did the OS receive the syscall and deny it?
4. Did the denial come from ACL, mount, or sandbox?
5. Which logs/audits confirm the decision source?
6. What minimal permissions suffice for a valid operation?

## 10. Lab C — Exhausting Quotas or Concurrency Limits

### 10.1. Objective

Create a workload with finite resource slots. When all slots are occupied, subsequent requests must obey policy: wait, time out, or reject.

Use a synthetic quota in the test harness, e.g.:

~~~text
resource: report-worker-slots
max_active: 2
max_waiters: 1
acquire_timeout: 2 seconds
~~~

Never intentionally exhaust real host RAM, disk, sockets, or file descriptors. A small logical quota suffices to observe resource manager behavior.

### 10.2. Running Baseline Under Limit

With `max_active=2`, launch two operations holding brief, finite leases. Record:

- Active count.
- Available slots.
- Waiter count.
- Acquire wait duration.
- Operation completion count.
- Release count.

Expected state while both run:

~~~text
active: 2
available: 0
waiters: 0
quota_state: at_capacity
~~~

Once both complete and release leases, state must return to `active=0, available=2`.

### 10.3. Inducing Quota Exhausted

Hold two leases for a bounded test duration and submit a third operation.

If the policy is reject when full, expected output:

~~~text
request: operation-03
acquire: rejected
error: RESOURCE_EXHAUSTED
active: 2
available: 0
waiters: 0
~~~

If the policy allows one waiter, operation 3 may enter the bounded wait queue. If the waiter times out before a slot frees, the outcome must be an acquire timeout—not missing dependency or permission denied.

### 10.4. Distinguishing Quota, Queue Full, and Timeout

| State | Meaning | Evidence |
| --- | --- | --- |
| Quota exhausted | No slots/capacity available immediately | Active/used hits max |
| Queue full | Cannot accept additional waiters | Pending count hits max waiters |
| Acquire timeout | Waited past deadline | Wait duration exceeds timeout |
| Resource leak | Leases not released on time | Active count stays elevated after completion |
| Backend unavailable | Owner cannot create new resources | Create/connect errors, not just max active |
| Policy denied | Caller unauthorized for quota/resource | Identity, tenant policy, or authorization result |

Multiple failures can co-occur in one incident. For instance, a slow backend prolongs lease hold times, exhausting the quota. There, quota exhaustion is the proximate symptom, while downstream latency or a leak is the deeper cause.

### 10.5. Observing Backpressure

With a bounded queue, incoming requests must wait or reject per policy. Monitor:

- Offered request rate.
- Accepted/completed/rejected rates.
- Active resources.
- Pending waiters.
- Queue wait duration.
- Acquire timeout count.
- Lease duration.
- Resource create/release counts.

If offered rate exceeds completion rate for long, queues fill to capacity. Bounded queues cap memory and latency; failing fast can be better than queuing requests past useful deadlines.

### 10.6. Verifying Release and Quota Recovery

After releasing the two held leases, resubmit operation 3. It should acquire a slot once quota capacity returns.

Verify error paths:

- Operation succeeds and releases.
- Operation throws an error yet still releases in cleanup/`finally`.
- Operation is cancelled before starting.
- Acquire timeout leaves no dangling lease.
- Double release does not push available count past max.
- Shutdown does not strand waiters indefinitely.

If `active` remains 2 after operations finish, inspect lease ownership and release paths before raising the quota.

## 11. Pseudocode for Controlled Fault Injection

A test harness can model all three faults via mock providers:

~~~text
run_scenario(profile):
    dependency_provider = profile.dependency_provider
    permission_provider = profile.permission_provider
    quota_provider = profile.quota_provider

    result = start_operation(
        dependency_provider,
        permission_provider,
        quota_provider
    )

    record(result.status, result.error_domain, result.evidence)
    assert_environment_isolated()
    return result
~~~

Scenario configurations:

~~~text
scenario A:
  dependency_provider = MissingDependency("renderer")

scenario B:
  permission_provider = DenyWrite("output/restricted")

scenario C:
  quota_provider = FixedQuota(max_active=2, max_waiters=1)
~~~

Fault injection should live at adapters/test seams. Never embed uncontrolled test-mode branches into production code or allow mock fixtures outside test environments.

## 12. Fault and Expected Evidence Matrix

| Fault | Expected error domain | Primary evidence | Recovery action |
| --- | --- | --- | --- |
| Dependency not found | Resolver/loader | Search paths, candidate list, version requirement | Restore fixture/path |
| Wrong dependency version | Compatibility | Candidate version and required range | Pick matching-version fixture |
| Dependency unreadable | OS access control | Path, identity, read permission | Grant minimum read permission |
| File write denied | Filesystem/authorization | Canonical path, identity, ACL | Restore lab ACL |
| Quota at max | Resource manager | Active/used/max | Release leases or reduce load |
| Wait queue full | Admission control | Pending/max waiters | Apply backpressure/reject |
| Acquire timeout | Deadline | Wait duration, deadline, queue state | Tune load/policy |
| Lease leak | Resource lifecycle | Lease age, acquire/release mismatch | Fix cleanup/release path |

Never classify based on a single error string. Combine error domain with state and metrics from the relevant component.

## 13. Shared Observability: Logs, Metrics, and Traces

Each fault run should emit enough signals to link cause and effect.

**Logs/events:**

- Run ID and scenario.
- Process identity.
- Operation and resource.
- Error domain/code.
- Resolved path or quota name.
- Phase and timestamp.
- Recovery action.

**Metrics:**

- Dependency resolution/load failures.
- Permission denied counts by operation class.
- Active/available/pending resource gauges.
- Acquire waits/timeouts/rejections.
- Resource lease durations.
- Operation success/failure rates.

**Traces:**

- Dependency resolve/load spans.
- Authorization/file operation spans.
- Resource acquire/queue wait spans.
- Error events and correlation IDs.

Avoid unbounded-cardinality metric labels like request IDs or arbitrary user-supplied paths. Per-run details belong in access-controlled logs and traces.

## 14. Identifying First Fault vs. Cascading Failures

An initial fault can trigger downstream symptoms:

- Missing dependency causes startup failure; supervisor restarts rapidly; logs surge.
- Permission denied blocks output writes; queues retry; workers hold leases longer.
- Quota exhaustion forces requests to wait; timeouts climb; clients retry; offered load increases further.
- Slow downstream lengthens lease holds; pools exhaust; unrelated requests stall too.

Establish chronological order:

1. Which event happened first?
2. Which component logged the first failure?
3. Which states/metrics changed immediately after?
4. Did retries or restarts amplify the trouble?
5. Are secondary errors masking the original fault?

A `RESOURCE_EXHAUSTED` log does not prove the quota is configured too low; a slow downstream dependency may simply prevent slots from releasing on time.

## 15. Testing Two Combined Faults

Once all three standalone labs pass, enable two faults simultaneously inside the harness:

- Missing dependency + permission denied reading the dependency directory.
- Permission denied + quota exhausted when workers fail to write output yet retain leases.
- Dependency latency + quota exhausted when resources stay held longer.

Combine only using bounded fixtures/mocks. Never exhaust real resources.

The goal is identifying which fault is the root cause, which is a consequence, and whether the system reports accurate error domains. Record event ordering and correlation IDs so separate requests are never confused.

## 16. Recovery: Returning the Environment to a Known State

Recovery is part of the lab itself, not an optional afterthought.

Recovery checklist:

1. Disable fault injection profiles.
2. Stop test processes/tasks.
3. Release any outstanding synthetic leases.
4. Restore dependency search paths and fixture versions.
5. Restore ACLs/permissions from initial snapshots.
6. Clear test waiters or queue states.
7. Confirm no lab child processes or file handles remain.
8. Confirm active/pending quota counts are back to 0.
9. Re-run the baseline.
10. Archive before/after evidence and mark the scenario reset.

Do not delete evidence needed for your report. If ACLs or dependency fixtures cannot be cleanly restored, stop the lab and reset the disposable workspace before continuing.

## 17. Verifying No Side Effects Outside the Workspace

After every scenario, verify:

- No system packages were removed or installed.
- No production services were restarted.
- No ACLs outside the workspace were altered.
- No machine-wide environment variables were modified.
- No host mounts or network policies were changed.
- No secrets were written into evidence.
- No lingering test processes or child processes remain.
- No leases or waiters remain in the quota simulator.

If running in a container, verify volume mounts and container privileges. If running in a VM, verify changes remain confined to the test VM's disk/identities.

## 18. Blind Fault Diagnosis Exercise

An instructor or test harness picks one of the three faults at random without telling the learner.

The learner receives only:

- A failed operation.
- A run ID.
- Restricted logs/metrics/traces.
- Read access to the lab workspace.

Tasks:

1. Identify the error domain.
2. Formulate two competing hypotheses.
3. Choose a check that distinguishes the two hypotheses.
4. Collect evidence.
5. Conclude proximate cause and root cause if determinable.
6. Propose minimal recovery.
7. Re-run the operation to verify.

You succeed when conclusions rest on evidence rather than arbitrarily granting broad permissions or bumping quotas.

## 19. Self-Check Questions

1. Dependency resolver reports not-found. Which search paths should be checked first?
2. The dependency file exists yet loading fails. Which causes besides missing dependency must be considered?
3. A process gets access denied writing a file. Why check process identity rather than looking only at the logged-in terminal user?
4. The allowed directory succeeds while the restricted directory fails. What does this prove, and what does it leave unproven?
5. Active quota hits max while the pending queue still has space. Should a new request wait or reject, and under what policy?
6. Active count fails to drop after the operation completes. How should acquire/release and ownership be inspected?
7. Why can raising quotas worsen downstream overload?
8. How can a quota error be a consequence of dependency latency?
9. When should mock providers be preferred over changing real ACLs or resource limits?
10. What evidence confirms the lab has returned to baseline?

## 20. Evaluation Criteria

| Competency | Needs work | Proficient |
| --- | --- | --- |
| Lab isolation | Touches resources outside workspace | All faults stay inside workspace/test harness |
| Dependency classification | Lumps not-found, version, and ABI | Identifies exact failing resolver/loader step |
| Permission analysis | Just retries with elevated privileges | Checks process identity, canonical path, effective access |
| Quota analysis | Blindly increases limits | Reads active, pending, timeouts, lease durations |
| Evidence collection | Captures only an error string | Captures logs/metrics/traces with run ID |
| Root cause | Jumps from symptom to conclusion | Tests competing hypotheses |
| Recovery | Just stops test | Restores fixtures, ACLs, quotas, and verifies baseline |
| Safety | Leaves side effects outside lab | Host/production state untouched |

## 21. Lab Result Report Template

~~~text
Lab:
Run ID:
Environment:
Application/build:
Runtime/OS:
Process identity:

Fault profile:
Expected behavior:
Observed behavior:

First failing component:
Error domain/code:
Resolved dependency/path/resource:
Relevant metric:
Relevant trace/log:

Root cause:
Contributing factors:
Recovery performed:
Baseline verification:

Unexpected side effects:
Follow-up action:
~~~

If evidence is insufficient, explicitly record `root cause: undetermined` and state the next check. Never present hypotheses as confirmed conclusions.

## 22. Pitfalls to Avoid

**"Dependency not found means it isn't installed."** No. The resolver may search the wrong path, reject an incompatible version or architecture/ABI, or hit a loader policy denial.

**"If the file exists, the process can read/write it."** No. Access depends on process identity, ACLs, directory traversal, mounts, and sandbox policies.

**"Running as administrator/root fixes permissions."** No. That hides permission bugs and expands blast radius.

**"Quota exhausted means the quota is too low."** No. Resources may be held too long, leaked without release, slowed downstream, or hit by an unexpected burst.

**"Bigger queues solve quota exhaustion."** No. Unbounded queues simply hold more pending work, raising memory usage and latency.

**"One error string identifies root cause."** No. Combine state, identity, paths, versions, and metrics.

**"You test resource exhaustion by filling up the real machine."** No. Use synthetic quotas or small bounded limits inside disposable environments.

**"Once fault injection stops, the lab resets itself."** No. Explicitly reset fixtures, ACLs, leases, queues, and processes, then re-verify baseline.

**"Retries always help recovery."** No. Retries cannot fix missing dependencies, invalid permissions, or misconfigured quotas; aggressive retries worsen overload.

**"One fault only produces one error."** No. One root fault can cascade into timeouts, retries, queue growth, and secondary resource exhaustion.

## 23. Key Takeaways

These three labs model three distinct failure layers:

1. **Missing dependency:** check resolver, search paths, version, architecture, ABI, and load policies.
2. **Missing permission:** check process identity, canonical paths, ACLs, mounts, and sandbox policies.
3. **Quota exhaustion:** check active/available/pending counts, acquire waits, timeouts, lease durations, and release paths.

In every case:

- Start with a passing baseline.
- Enable one fault at a time before testing combinations.
- Record run ID and error domain.
- Gather evidence from the exact runtime/OS/resource-manager layer.
- Separate root faults from cascading errors.
- Restore state and re-run the baseline.
- Keep all actions inside an isolated workspace or test harness.

A good exercise does not stop at breaking things. Learners must prove where the failure originated, why it happened, which signals confirm it, and how to recover without widening privileges or causing unintended impact. This is core runtime diagnostic skill for programs and software in general, independent of programming language.
