# Cleaning Up the Environment Even When Scans Fail, Are Canceled, or Time Out

A DevSecOps pipeline may create **containers**, ephemeral staging environments, test databases, test users, report files, OWASP ZAP proxies, CodeQL build processes, or time-bound secrets to test an application. When a scanner succeeds, teams usually remember to clean up those resources. But what happens when **Semgrep has a configuration error**, a **CodeQL build fails**, **ZAP times out**, a user clicks **Cancel**, a runner loses connectivity, or a workflow is superseded by a new commit?

A failed job without cleanup can leave behind open service ports, active test accounts, undrained queues, files containing sensitive data, or cloud resources that continue incurring charges. A poorly implemented cleanup is even more dangerous: accidentally deleting a shared database, corrupting another job's data, overwriting the original scan failure, or causing a dashboard to report **"0 findings"** when the scanner never ran completely.

The lesson **"Cleaning Up the Environment Even When Scans Fail, Are Canceled, or Time Out"** belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The module focuses on distinguishing **SAST** (Semgrep, CodeQL) and **DAST** (ZAP), reading/verifying findings, handling false positives, and integrating security checks into pipelines. This lesson explains how to design a **reclaimable resource lifecycle**, even when the normal execution path never reaches the final step.

**Core message:** Safe cleanup requires **three layers**: in-process cleanup while alive, a pipeline finalization step if the runner/coordinator is still operating, and an **independent lease/TTL-based reconciler** for cases where all internal hooks fail to run. No single `finally`, `trap`, or `always()` statement can guarantee cleanup after every failure mode.

> All examples apply only to **owned test resources**, verified paths, least privilege, and authorized environments. Do not run resource deletion scripts against production or shared resources. Illustrative commands must be adapted to your system and tested before use.

## Learning Objectives

After this lesson, you will be able to:

1. Identify resources created by SAST/DAST pipelines and the risks if they are left behind.
2. Distinguish cleanup behavior across **success, scanner error, assertion failure, manual cancellation, timeout, runner crash, and coordinator failure**.
3. Design an **inventory, owner tag, lease ID, TTL, and allowlist** to reclaim only resources belonging to the scan run.
4. Explain the scope and limitations of **Bash `trap`, PowerShell `try/finally`, GitHub Actions `always()`, GitLab `after_script`, and Jenkins `post { always }`**.
5. Understand why an **external reconciler** is required instead of relying blindly on a single runner's hooks.
6. Preserve **exit codes and scanner error evidence** while clearly surfacing cleanup failures.
7. Clean up each resource type properly: containers, Kubernetes namespaces/Jobs, DB fixtures, queues, test accounts, tokens, ZAP proxies, temporary directories, and artifacts.
8. Build **idempotent**, time-bounded, race-resistant cleanup workflows that prevent accidental deletion of shared resources.
9. Use **non-load-generating** integration/unit tests to verify cleanup on job interruption without using production resources as fault-injection targets.
10. Integrate checks into CI/CD alongside a dashboard tracking orphaned resources, lease expiration, and scan integrity status.

## 1. Why Is Cleanup a Security Requirement, Not Just Cost Savings?

If a test job finishes provisioning staging and runs ZAP, the created resources may:
- Contain a vulnerable application image, temporarily open HTTP ports, or mock admin endpoints.
- Hold **tokens**, cookies, test passwords, or keys with system access privileges.
- Connect to unintended databases/queues/caches or external integrations.
- Store HAR files, requests/responses, SARIF files, or logs containing sensitive data.
- Consume CPU, memory, connection pools, disk, and cloud budget.
- Leave behind uncleaned user/sessions, object storage, or export jobs.
- Continue sending webhooks, emails, or retry tasks after the pipeline finishes.
- Interfere with subsequent jobs, produce false findings, or skew baselines.

**Cleanup is part of the security boundary**: resources should exist only within their approved **time window, access permissions, and ownership scope**.

### 1.1. Simple Lifecycle Example

```mermaid
flowchart LR
    A["CI receives commit"] --> B["Provision staging/fixtures"]
    B --> C["SAST / DAST"]
    C --> D["Save redacted report"]
    D --> E["Clean up resources"]
    E --> F["Verify cleanup"]
    F --> G["Record scan and cleanup results separately"]
```

The flow above is only the **happy path**. When C fails or the runner is stopped, E may never run if steps are written strictly sequentially.

### 1.2. Consequence Matrix

| Leftover Resource | Security Risk | Operational Risk |
| --- | --- | --- |
| Staging with test APIs | Temporary endpoints remain accessible | Cost, port/route collisions |
| Scanner secret/token | Credentials persist beyond intended lifetime | Failure to revoke privileges promptly |
| ZAP container/VM | Proxy retains traffic and sessions | Consumes CPU/RAM, continues receiving traffic |
| DB schema/fixture | Synthetic data gets mixed; may contain PII if misconfigured | Disk exhaustion and corrupted test data |
| Test queue/job | Workers process tasks after job ends | Backlog, unintended emails/webhooks |
| SARIF/JSON/HAR files | Tokens, paths/source info retained too long | Disk full, stale report mistakenly reused |
| Cloud namespace/stack | Service accounts/ingresses retain permissions | Cost accrual and quota exhaustion |
| Build cache/CodeQL database | Code and metadata left in unintended locations | Disk/runner starvation |

**"Test data" does not mean "harmless"**: a misconfigured connection can still reach real services.

## 2. Classifying Resources by Ownership and Deletability

Not every resource in a pipeline is allowed to be deleted.

| Category | Examples | Rule |
| --- | --- | --- |
| **Owned ephemeral** | Test containers, run-ID namespaces, dedicated schemas | May be deleted after verifying owner/scope |
| **Owned but stateful** | DB fixtures, test users, queue messages | Clean up via API/transaction/runbook; check side effects |
| **Shared infrastructure** | Clusters, DB instances, Redis servers, CI runner pools | Do not delete; delete only dedicated sub-allocations |
| **External dependency** | Payment sandbox, SMTP sandbox, webhook receiver | Clean up per dedicated contract; do not delete others' data |
| **Evidence/artifact** | Redacted reports, scanner logs | Retain per retention policy; do not blindly delete |
| **Credentials** | Short-lived tokens, temporary API keys | Revoke/expire via governance mechanism; not just file deletion |
| **Production asset** | Real services, real data buckets | **Outside the scan job's cleanup scope** |

### 2.1. Distinguishing Resource Scope

A test Kubernetes namespace may be owned by the job, but the **cluster** does not belong to the job. A DB schema may be created by the job, but the database server and instance may be shared. A temporary S3 prefix may be dedicated, but deleting the **bucket** is forbidden.

You must specify the exact **smallest reclaimable unit**.

### 2.2. The "No Proof of Ownership, No Deletion" Rule

If cleanup cannot verify:
- resource ID;
- target environment;
- run ID/owner;
- resource type;
- namespace/prefix;
- lease/expiry;
- whether another job is actively using it;

then **halt deletion**, record `CLEANUP_BLOCKED_UNVERIFIED_OWNERSHIP`, and escalate to an authorized owner. Do not guess resources with a broad glob.

## 3. Job Termination Modes and Cleanup Executability

| Scenario | Can in-process hook run? | Can CI hook run? | Independent reconciler needed? |
| --- | --- | --- | --- |
| Scan succeeds | Yes | Yes | Recommended to check for leftovers |
| Scanner exits non-zero | Yes if shell is still alive | Usually yes | Yes |
| Assertion/test fails | Yes | Usually yes | Yes |
| Handled exception | Yes via `finally`/`defer` | Usually yes | Yes |
| Job timeout | Possibly before being killed | Depends on runner and grace period | **Yes** |
| Manual cancellation | May receive signal; not guaranteed | May be terminated immediately | **Yes** |
| SIGTERM/graceful stop | Hook may run | System-dependent | **Yes** |
| SIGKILL/OOM kill | **No**—cleanup cannot run in killed process | Runner may be gone | **Yes** |
| Runner power loss/crash | No | Not guaranteed | **Yes** |
| Coordinator/network outage | Not guaranteed | Not guaranteed | **Yes** |
| Workflow superseded by concurrency | May be canceled | Should not assume cleanup runs | **Yes** |
| Mid-provisioning failure | Only if hook was installed and inventory recorded first | Possibly | **Yes** |

**Never treat "always runs" as absolute.** Mechanisms like `always()`, `finally`, or `post` only operate under specific conditions. When a process no longer has an opportunity to execute, only a **separate, still-living resource manager** can reclaim the resources.

### 3.1. When Is Cleanup "Not Guaranteed Immediately"?

An abandoned cloud resource may need to wait for:
- Control plane connectivity recovery.
- Lease expiration.
- Reconciler re-scan.
- Provider acceptance of the delete request.
- Finalizers/workers releasing underlying resources.
- Verification of actual deletion rather than merely issuing a delete request.

Therefore, a reasonable guarantee is typically **eventual cleanup within a defined SLO**, rather than "everything disappears the instant Cancel is clicked."

## 4. Three Complementary Cleanup Layers

```mermaid
flowchart TD
    A["Job creates test resources"] --> B["Layer 1: try/finally / trap / defer"]
    B --> C["Layer 2: CI job/step post/always while runner is alive"]
    C --> D["Layer 3: Independent lease reconciler / TTL"]
    D --> E["Verify resources are gone"]
    E --> F["Record cleanup status + alert if orphans remain"]
```

### Layer 1 — In-Process

Suitable for:
- Temporary directories.
- Spawned subprocesses.
- File handles.
- Test containers still managed by the script.
- Sessions/proxies with a stop API.

Mechanisms: `try/finally`, `defer`, `trap EXIT`, context managers. **Cannot catch SIGKILL or machine loss.**

### Layer 2 — Pipeline Level

Suitable for:
- Uploading reports before teardown.
- Revoking temporary credentials.
- Deleting inventoried stacks/namespaces/fixtures.
- Recording the cleanup outcome.

Mechanisms: `if: always()`, `after_script`, `post { always { ... } }`, or a dedicated finalizer job. **Not guaranteed if the entire pipeline is canceled or the runner disappears.**

### Layer 3 — Independent Reconciler

A service/job outside the pipeline lifecycle:
- Reads inventory/leases.
- Finds expired test resources.
- Verifies owner/labels and confirms no valid run is still active.
- Reclaims resources per type using least privilege.
- Records results and retries within a budget.
- Alerts on undeletable orphans.

**Layer 3 is the safety net when both Layers 1 and 2 fail.**

## 5. Invariants to Protect

A cleanup design can establish the following invariants:

1. **Never delete out-of-scope resources**: every operation requires an owner and environment allowlist.
2. **Never delete another run's resources**: colliding run IDs must be disambiguated by instance/UID.
3. **Never let credentials outlive their TTL**: use short-lived secrets and revoke when needed.
4. **Never lose scanner failure evidence**: scan errors and cleanup errors are recorded **separately**.
5. **Never clean up before minimal reports are collected**: without extending retention beyond policy.
6. **Never create silent orphans**: enforce leases/TTLs and an orphan detector.
7. **Repeated cleanup must not break state**: idempotent for already-deleted resources.
8. **Never delete shared data via wildcards**: delete only by exact IDs or verified selectors.
9. **Never allow resources to live indefinitely just because CI was killed**.
10. **Never report cleanup success merely upon sending a delete request**: verify terminal state with the provider.
11. **Never allow a job to resume using resources after its lease expires**: combine lease fencing and ownership checks.
12. **Never allow scans to continue running outside the authorization window after cancellation**.

These invariants require **tests and metrics**, not just documentation in a design spec.

## 6. Resource Manifest: Record Before and After Provisioning

To clean up accurately, you must know **what was created**. Do not wait until the end of the scan to build the list.

### 6.1. Record Intent First, Then Record Real Resource IDs

Recommended sequence:
1. Generate a **unique run ID** and a lease/intent record in durable storage.
2. Specify the allowed environment, owner, TTL, and planned resource types.
3. Provision resources with **owner/lease labels** if the provider supports them.
4. Record the returned **resource ID/UID** into the manifest immediately after provisioning.
5. If provisioning fails partway through, the reconciler can still locate resources via owner/lease labels.
6. Run the scan only after a preflight check on resource scope and readiness.
7. Update lifecycle status in the manifest.
8. Clean up and verify each resource; flag any leftovers.

### 6.2. Internal Manifest Example

```yaml
# Internal model; not a standard Kubernetes/GitHub Actions schema.
scan_resource_manifest:
  run_id: "ci-1234-attempt-2"
  lease_id: "lease-6b14"
  owner_team: "security-platform"
  environment: "isolated-staging"
  status: "ALLOCATING"
  created_at: "2026-12-07T10:00:00Z"
  expires_at: "2026-12-07T10:30:00Z"
  resources:
    - type: "kubernetes-namespace"
      name: "dast-ci-1234-2"
      namespace_or_region: "test-cluster"
      uid: "record-provider-uid"
      owner_label: "lease-6b14"
      delete_allowed: true
    - type: "database-schema"
      name: "ci_1234_2"
      instance: "isolated-staging-db"
      owner_label: "lease-6b14"
      delete_allowed: true
    - type: "api-token"
      token_alias: "scanner-ci-1234-2"
      revoke_method: "approved-identity-provider-api"
      secret_value_logged: false
  report_retention:
    sanitized_findings: "retain-per-policy"
    raw_proxy_traffic: "delete-per-policy"
  cleanup:
    state: "NOT_STARTED"
    verified_resource_count: 0
    remaining_resource_count: 3
```

**Never write token values into the manifest.** Date and ID values are illustrative examples, not records of an actual run. Because the manifest contains permissions and topology, it must also be protected according to policy.

### 6.3. Naming IDs to Avoid Collisions

A name like `staging-test` shared across multiple CI runs creates a risk of accidental deletion. Include:
- Run ID + attempt + a collision-resistant identifier.
- Provider-assigned UID.
- Owner label/annotation.
- Lease ID bound to the current run.
- Cluster/namespace/account/region scope.
- Bounded TTL.
- Durable metadata storage outside the runner if independent reclamation is required.

**Do not rely solely on display names**, because names can be reused after an old resource is deleted.

## 7. Preflight: Verifying Conditions Before Creating Resources

| Condition | Question | If Not Met |
| --- | --- | --- |
| Target allowlist | Is the cluster/account/DB an authorized staging target? | Do not provision |
| Permission | Does the CI identity have exact least privilege? | Do not run with broad admin keys |
| Manifest storage | Is there durable lease storage? | Do not create hard-to-reclaim resources |
| Owner | Who handles orphans/cleanup failures? | Do not start active DAST |
| TTL | Are there an explicit expiration and a reaper worker? | Do not provision persistent resources |
| Quota | Maximum namespaces/VMs/tokens allowed? | Do not raise quotas just "to let the scan run" |
| Data isolation | Are DB, queue, SMTP, and webhooks sandboxed? | Fall back to mocks/unit tests |
| Secrets | Are short-lived tokens and revocation available? | Do not use long-lived secrets |
| Reporting | Is there storage for sanitized artifacts outside the target? | Record missing prerequisite |
| Stop mechanism | Are a kill switch and monitoring present? | Defer tests with side effects |
| Cancellation | Is there a reclamation layer after runner failure? | Do not use ephemeral cloud stacks |
| Retention | How long are logs/HAR/SARIF retained? | Redesign before scanning |

A failed preflight check should transition the pipeline to **INCOMPLETE/BLOCKED**, not generate a `0 findings` report.

## 8. Resource Provisioning: Prefer Minimal Resources and Short Lifetimes

Key principles:
- **Reuse shared base images** while provisioning isolated namespaces/schemas/fixtures.
- Open only required ports; restrict egress.
- Create least-privilege test service accounts.
- Cap container counts/CPU/memory and request counts.
- Use short leases that can be conditionally renewed (heartbeat).
- Do not use resource names without a run ID.
- Do not let scanners auto-discover or delete out-of-scope resources.
- Do not allow unbounded provisioning on retries.
- Generate an **idempotency key** for provisioning APIs if the provider supports it.
- Halt the scan when the lease/heartbeat cannot be renewed per policy.

### 8.1. Provisioning Can Also Fail Mid-Way

For example:
1. The cloud provider creates a VM, but the response to CI times out.
2. CI assumes the VM was not created and retries once.
3. Two VMs now exist, while the manifest records only the second VM.
4. The first VM becomes an orphan.

To prevent this:
- Attach owner/lease tags **directly in the creation call**.
- Use idempotency tokens or look up by lease before retrying.
- Have the reconciler find all resources by owner/lease and verify UIDs.
- Cap retry counts and total provisioning cost.
- Do not create resources outside the test inventory/namespace.

## 9. Cleanup Ordering: Stop New Traffic Sources Before Deleting Infrastructure

You should not delete a database before stopping workers writing to it. A reference ordering:

1. **Stop issuing new requests** from the scanner/client/test harness.
2. Stop new scheduled jobs and retry sources.
3. Wait for or cancel in-flight tasks up to a deadline.
4. Revoke temporary tokens/permissions where appropriate to block new access.
5. Drain/cancel test queues and handle side effects per the runbook.
6. Save sanitized results/error logs required by retention policy.
7. Delete fixtures, object prefixes, and dedicated test data.
8. Stop/delete test containers, pods, namespaces, and VMs.
9. Clean up temporary files, sensitive caches, and proxy sessions.
10. Verify no active resources or credentials remain.
11. Close the lease and record the cleanup outcome.
12. Alert on any orphans, uncertainty, or exceeded deadlines.

**Order may vary by architecture.** For example, if you need to save DB logs before teardown, capture the logs during the evidence-capture step; do not delete the data source and then attempt to collect evidence.

### 9.1. Do Not Confuse Stop with Delete

- **Stop process:** containers and volumes may remain.
- **Delete container:** images, volumes, and networks may remain.
- **Delete namespace:** finalizers may keep objects from disappearing.
- **Revoke token:** tokens may remain valid briefly due to caches/TTLs.
- **Delete object prefix:** must account for versioned objects, soft delete, and retention locks.
- **Destroy stack:** the provider may still hold resources untracked by the state file.

Cleanup must include **verification**, not merely calling an API and assuming completion.

## 10. Bash `trap`: In-Process Cleanup on Linux While Possible

`trap` is useful for **process exit** and catchable signals. It **does not run after SIGKILL, OOM kill, or runner loss**.

### 10.1. A Safe Example Operating Only on a Temporary Directory

This example **operates solely on a self-created temporary directory**, without touching networks, Kubernetes, or databases. It is illustrative Bash and **was not executed during authoring**.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

workdir=""

cleanup() {
  local scan_rc=$?
  local clean_rc=0
  trap - EXIT
  set +e

  if [[ -n "$workdir" && -d "$workdir" ]]; then
    # For local demos, the path is allocated by mktemp itself.
    case "$workdir" in
      /tmp/ci-sast-dast.*)
        rm -rf -- "$workdir"
        clean_rc=$?
        ;;
      *)
        printf 'Refuse unsafe cleanup path: %s\n' "$workdir" >&2
        clean_rc=2
        ;;
    esac
  fi

  if (( clean_rc != 0 )); then
    printf 'CLEANUP_FAILED rc=%d\n' "$clean_rc" >&2
    # Scan succeeded but cleanup failed -> job must still fail.
    if (( scan_rc == 0 )); then
      scan_rc=70
    fi
  fi

  exit "$scan_rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

workdir="$(mktemp -d /tmp/ci-sast-dast.XXXXXXXX)"
printf 'A test fixture\n' > "$workdir/fixture.txt"

# In this lesson, this simply simulates a check command:
test -s "$workdir/fixture.txt"
```

**Limitations and preconditions:**
- The script targets **Bash** with a compatible `/tmp` and `mktemp` environment. Not for direct use on Windows.
- A suitable `/tmp` directory must exist; the code uses a name check as a preliminary guard. Production systems need stronger **directory ownership, canonical path, and race/symlink safety** verification; avoid running with elevated privileges.
- `rm -rf` is used here only for a **fixed-prefix `mktemp`-created path**; never copy this pattern for shared directories.
- `trap EXIT` does not run after SIGKILL; use an external TTL/reconciler for other resources.
- Upon SIGTERM, the shell may fail to clean up if child jobs do not yield control before the grace period expires; subprocesses need separate lifecycle management.
- Never allow cleanup commands to call production delete APIs based on unverified environment variables.

### 10.2. Why Preserve the Original Exit Code?

An anti-pattern:

```bash
scanner-command
cleanup-command
# If cleanup-command exits 0, CI may see only the success of the last command.
```

If the scanner fails but cleanup succeeds, a careless wrapper may report the job as passing. You must:
- Record `scan_exit_code` before cleanup.
- Record `cleanup_exit_code` **separately**.
- Never mask scanner errors with `|| true` without storing the status.
- Enforce an aggregation policy: **scanner failed => analysis incomplete**, cleanup failed => environment incident.
- In the Bash example above, a cleanup failure changes the exit code only if the initial scan succeeded; if both fail, preserve the scan error and **log** the cleanup failure as well.

**A single exit code cannot tell the whole story.** CI reports need both statuses with provenance.

## 11. PowerShell `try/finally` on Windows Runners

PowerShell can use `try/finally` for cleanup when the script handles errors. However:
- `finally` is not guaranteed after a forced kill or process loss.
- Native executable failures are not always converted into PowerShell exceptions.
- You must inspect `$LASTEXITCODE` from the scanner and use `throw`/`exit` appropriately.
- `Remove-Item -Recurse` requires **-LiteralPath** and scope verification.
- Never perform "path guessing" cleanup simply because a variable is empty.

### 11.1. Example Deleting Only a Temp File Created by the Script Itself

```powershell
$ErrorActionPreference = "Stop"
$testFile = Join-Path ([System.IO.Path]::GetTempPath()) (
    "devsecops-demo-" + [guid]::NewGuid().ToString("N") + ".txt"
)
$scanExitCode = 0

try {
    Set-Content -LiteralPath $testFile -Value "local test fixture"
    if (-not (Test-Path -LiteralPath $testFile)) {
        throw "Test file missing"
    }
    # Replace this section with the approved scan step in a real workflow.
}
catch {
    $scanExitCode = 1
    Write-Error -ErrorRecord $_ -ErrorAction Continue
}
finally {
    if (Test-Path -LiteralPath $testFile) {
        Remove-Item -LiteralPath $testFile -Force
    }
}

if ($scanExitCode -ne 0) {
    exit $scanExitCode
}
```

This example handles a simple temp file; a cleanup error inside `finally` could cause the script to throw and hide scanner details unless both errors are saved/logged separately. For cloud resources, use a **cleanup service** that verifies owner/lease rather than putting broad delete APIs in `finally`.

### 11.2. Practical Handling of External Commands

When a native command like `semgrep` or `codeql` returns non-zero:
- Save `$LASTEXITCODE` immediately after the command.
- Distinguish an exit caused by policy findings from an exit caused by a scanner error.
- Save artifacts before cleanup when permitted.
- Pass the scan status to the aggregation step without overwriting it with `Remove-Item`'s status.

Do not treat PowerShell's `$?` after a subsequent command as the scanner's status.

## 12. `try/finally` in Python, Java, and Test Runners

In Python:
- `finally` runs when control flow leaves `try` normally or via a handled exception.
- The `with` context manager is suited for files, sockets, or resource wrappers.
- `atexit` is not guaranteed after `SIGKILL`, hard crashes, or `os._exit()`.
- A canceled coroutine can still run cleanup in `finally`, but cleanup needs an independent deadline and cancellation handling.
- Out-of-process resource provisioning still requires leases.

```python
# Training pseudocode: resource manager implemented by the project.
lease = create_lease_before_provisioning()
resource = None
try:
    resource = create_isolated_test_resource(lease=lease)
    record_resource_in_manifest(lease, resource)
    run_authorized_scan(resource)
finally:
    # Do not rely solely on finally; the reconciler also reads the lease.
    request_safe_cleanup_by_lease(lease)
```

**Function names are purely illustrative**, not built-in Python libraries. `finally` can still fail; cleanup status must be reported, and a reconciler is needed if the process is killed.

In Java/JUnit, `@AfterEach`/`@AfterAll` or `try-with-resources` helps clean up within the test lifecycle, but:
- A killed/OOM test JVM may skip hooks.
- If the test framework skips running tests due to filters or build errors, no cleanup hooks are invoked.
- Resources residing in the cloud or DB must be provisioned with leases outside the JVM.

## 13. GitHub Actions: What `if: always()` Helps With—and What It Doesn't

In GitHub Actions, a step or job conditioned with `always()` may be evaluated to run even if a previous step fails or the workflow is canceled, per platform semantics. However, it **cannot guarantee that a cleanup step actually finishes** when:
- The runner was killed or lost network access.
- The job hits a forced timeout.
- The workflow is deleted/canceled before cleanup is scheduled.
- The cleanup action itself times out or lacks credentials.
- The resource provider rejects the deletion.

### 13.1. Controlled Workflow Skeleton

```yaml
# Reference structure example; not a standalone working workflow.
name: Security scan with cleanup
on: workflow_dispatch

permissions:
  contents: read

jobs:
  scan:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Preflight and create durable lease
        run: |
          # scripts/* must be implemented by the team; not included in the example.
          ./scripts/verify-approved-test-scope.sh
          ./scripts/create-scan-lease.sh

      - name: Provision isolated resources
        run: ./scripts/provision-owned-test-environment.sh

      - name: Run approved SAST/DAST scan
        timeout-minutes: 10
        run: ./scripts/run-approved-scan.sh

      - name: Capture sanitized evidence
        if: always()
        run: ./scripts/save-sanitized-scan-evidence.sh

      - name: Cleanup owned resources
        if: always()
        timeout-minutes: 3
        run: ./scripts/safe-cleanup-by-lease.sh

      - name: Verify cleanup status
        if: always()
        run: ./scripts/verify-and-report-cleanup.sh
```

**Do not copy and run directly**: `scripts/*` are business placeholders that must be written, reviewed, and least-privileged. `actions/checkout@v4` is an illustrative version; verify against releases and your organization's action-pinning policy during implementation.

### 13.2. Pitfalls to Avoid

- Do not use `continue-on-error: true` to turn scanner failures into successes without a report integrity gate.
- Do not treat `always()` as a replacement for an external TTL.
- Do not enable `cancel-in-progress: true` and assume a canceled job will have enough time to clean up.
- Do not use the same static namespace name across concurrent workflow runs.
- Do not store access tokens inside uploaded artifacts.
- Do not run untrusted PR code with broad cloud deletion permissions.
- Do not let a "verify cleanup" script read an empty report file and declare a pass.

### 13.3. Cancellation and Concurrency Issues

When a new commit cancels an older workflow:
1. The old job may be stopped mid-provisioning or mid-scan.
2. The new job starts before the old resources are cleaned up.
3. If the same resource name is used, the old job's cleanup may delete the new job's resources.

Prevention:
- Per-run resources + unique UIDs.
- Lease/owner fencing.
- Intentional CI concurrency policies.
- An independent reconciler verifying run state.
- Never delete by generic names like `staging-test`.

## 14. GitLab CI: `after_script`, `when: always`, and Runner Limits

GitLab CI supports mechanisms such as `after_script` and jobs with `when: always`, but behavior during **cancel/timeout** depends on the GitLab/Runner version, executor implementation, and timeout budget. Never claim they always run after every failure.

### 14.1. Illustrative GitLab Skeleton

```yaml
stages:
  - scan
  - cleanup

security_scan:
  stage: scan
  script:
    - ./scripts/verify-approved-test-scope.sh
    - ./scripts/create-scan-lease.sh
    - ./scripts/provision-owned-test-environment.sh
    - ./scripts/run-approved-scan.sh
  after_script:
    - ./scripts/try-save-sanitized-evidence.sh
    - ./scripts/try-safe-cleanup-by-lease.sh

cleanup_reconcile:
  stage: cleanup
  when: always
  script:
    - ./scripts/reconcile-expired-or-failed-run-leases.sh
```

This is a **design layout**, not runnable commands without scripts, permissions, a state store, and runner policies. A `when: always` job within the same pipeline **can still fail to execute** if the pipeline or runner is canceled. A reconciler running from an external scheduler outside the pipeline serves as the independent safeguard.

### 14.2. Preserve Evidence Before/Outside `after_script`

Some pipelines upload artifacts after `after_script`. However:
- Timeouts/cancellations can cut into remaining execution time.
- Report uploads can fail.
- JSON/SARIF files may be incomplete.
- Cleaning up the workspace too early can erase evidence.

Use the sequence **capture redacted evidence → cleanup → verify**, plus a **durable external event log** for higher-risk runs. Never put tokens into reports just for debugging.

## 15. Jenkins: `post { always }` Also Has Failure Boundaries

In Jenkins Declarative Pipeline, `post { always { ... } }` can be placed at the pipeline or stage level to run logic when the pipeline concludes per Jenkins semantics. However:
- Losing an agent can render the workspace inaccessible.
- Controller/agent/network failures can prevent logic from finishing.
- The cleanup shell script itself can fail.
- Script/credential lifetimes must be managed.
- Deleting a workspace does not mean cloud resources were cleaned up.

### 15.1. Illustrative Jenkinsfile Example

```groovy
pipeline {
    agent any
    options {
        timeout(time: 20, unit: 'MINUTES')
    }
    stages {
        stage('Preflight') {
            steps {
                sh './scripts/verify-approved-test-scope.sh'
                sh './scripts/create-scan-lease.sh'
            }
        }
        stage('Scan') {
            steps {
                sh './scripts/provision-owned-test-environment.sh'
                sh './scripts/run-approved-scan.sh'
            }
        }
    }
    post {
        always {
            // Helper must verify lease ownership and scope before deleting.
            sh './scripts/safe-cleanup-by-lease.sh'
        }
    }
}
```

**This is a skeleton**; the scripts are not included. A stopped Jenkins controller or agent may fail to execute `post`; use an independent lease/reaper for any resource living outside the agent.

### 15.2. Cleanup Failures Can Alter the Build Result

Always preserve:
- The scan result.
- The cleanup result.
- If the build fails due to the scanner and cleanup also fails, record both.
- If the scan passes but cleanup fails, the job must not report the environment as clean.
- Alert the platform owner when orphans persist.

Do not rely solely on "red/green" colors to determine the root cause.

## 16. Kubernetes: Jobs, Namespaces, TTLs, and Finalizers

Kubernetes provides several helpful mechanisms, each with its own scope:
- **`activeDeadlineSeconds`** can limit a Job's runtime.
- **`ttlSecondsAfterFinished`** allows the TTL controller to clean up a Job after it finishes under controller conditions.
- **Owner references/Garbage Collection** handle dependent objects when an owner is deleted per matching semantics.
- **Namespace deletion** can reclaim resources inside a namespace, provided the namespace is **strictly dedicated** to the scan.
- **Finalizers** can prevent a delete request from immediately removing the actual resource.
- PVCs/volumes and external resources are not necessarily cleaned up with the Job.

### 16.1. A Job with Timeout and TTL

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: scanner-demo-ci-1234
  namespace: isolated-ci-tests
  labels:
    app.kubernetes.io/part-of: devsecops-training
    test-run: ci-1234
spec:
  activeDeadlineSeconds: 600
  ttlSecondsAfterFinished: 120
  backoffLimit: 0
  template:
    metadata:
      labels:
        test-run: ci-1234
    spec:
      restartPolicy: Never
      containers:
        - name: scan
          image: example.invalid/approved-scanner@sha256:REPLACE_WITH_REAL_DIGEST
          command: ["/bin/sh", "-c"]
          args:
            - "echo Training skeleton: no actual scan configured"
```

**Do not deploy this example directly**: the image digest is a placeholder, the namespace is assumed to exist, and the command only echoes text. `ttlSecondsAfterFinished` does not clean up resources outside the Job such as DB schemas or tokens. A stuck/running Job may not reach a Finished state on time if the controller or node has issues; observability is still required.

### 16.2. Dedicated Namespaces Are Better Than Deleting Resources in a Shared Namespace

When each scan receives a dedicated namespace:
- Attach labels/annotations and a lease.
- Restrict ServiceAccount/RBAC and ResourceQuota.
- Block egress outside the allowlist.
- Verify the namespace UID matches the run before deleting.
- Never delete the cluster, `kube-system`, or shared namespaces.
- Wait for and observe the namespace reaching deletion completion.
- Check external LoadBalancers/PVCs/secrets and spawned cloud resources.

A shared namespace named `test` **must never** be cleaned up with a namespace deletion command.

### 16.3. When a Namespace Is Stuck in `Terminating`

Do not strip finalizers en masse to force a namespace to vanish. Instead:
1. Identify which resource/finalizer is stuck.
2. Check whether external cleanup still needs to run.
3. Follow an authorized runbook to release it safely.
4. Record the orphan and alert the owner.
5. Never apply destructive workarounds to production.

## 17. Docker/Compose and Scanner Processes

A SAST/DAST job may create:
- Application containers.
- Database containers.
- ZAP proxies.
- Docker networks.
- Named volumes.
- Images/caches.
- Report files in a mounted workspace.
- Processes holding local ports.

### 17.1. Common Cleanup Mistakes

- Running only `docker stop` without deleting scoped volumes/networks.
- Running `docker system prune -a` on a shared runner, disrupting other jobs.
- Using a fixed Compose project name so job A's cleanup breaks job B.
- Running `docker compose down -v` on a project with shared volumes.
- Failing to save redacted logs before teardown.
- Leaving ZAP containers running in the background after shell exit.
- Letting runners hold an unnecessary privileged Docker socket.

**Never run host-wide prune in a scanner job.** Only clean up resources with a **verified owner/label/project ID**.

### 17.2. Compose Rules Pattern

Each run needs:
- A unique project name.
- Labels tied to run/lease.
- Dedicated volumes, never pointing to production data.
- A dedicated network.
- Memory/CPU/time limits.
- Cleanup scripts validating project ID and working directory.
- Verification that containers/volumes/networks are gone.
- Label-based fallback reaper.

**Do not assume `docker compose down` cleans up cloud credentials, DB fixtures, or external queues.**

## 18. OWASP ZAP: Cleaning Up Proxies and DAST Sessions Properly

DAST differs from SAST because it involves **runtime state** and live requests. ZAP may:
- Hold HTTP history, cookies, and authorization headers.
- Open a local proxy listener or browser profile.
- Execute spiders, passive scans, or active scanners.
- Store session/context configurations.
- Write reports, HAR files, and raw traffic.
- Generate requests to apps/workers as cleanup begins.

### 18.1. Sensible ZAP Cleanup Sequence

1. Stop **issuing new requests** within the target scope.
2. If the scanner is still alive, request scan/spider stop via supported APIs.
3. Give in-flight requests a **bounded grace period**.
4. Capture **sanitized reports and errors**; do not copy raw cookies/tokens.
5. Stop the ZAP process/container/browser session.
6. Revoke test accounts/tokens or let TTLs expire.
7. Clean up raw history/HAR files per retention policy.
8. Clean up the test app/DB/queue after the scanner is no longer using them.
9. Verify the test target has no lingering tasks/credentials.
10. Record cleanup evidence and gaps if the tool was killed before exporting a report.

### 18.2. When ZAP Times Out, How Must the Scan Result Be Marked?

If active scanning did not finish:
- `scan_state = TIMED_OUT`.
- `analysis_integrity = INCOMPLETE`.
- `findings_observed` may still hold value, but **coverage is insufficient**.
- `cleanup_state` must be checked separately.
- Do not fabricate an `alerts: []` report if no valid report exists.
- Do not automatically raise timeout/concurrency and re-scan out of scope.

**A timeout is not a success condition.** An HTTP 504 from the target is not "proof that resource limits were verified."

## 19. Semgrep and CodeQL: What to Clean Up After SAST?

SAST typically does not invoke runtime targets, yet it still creates:
- Checkouts/source mirrors.
- Build outputs and generated files.
- CodeQL databases and intermediate extraction results.
- Child compilers/processes, language servers, or build daemons.
- Semgrep caches and parser temporary files.
- SARIF/JSON reports and logs.
- CI credentials used to fetch dependencies/private sources.
- Docker layers/ephemeral volumes if the scanner runs in a container.

### 19.1. Semgrep

After scanning:
- Verify scan completion, scanned/skipped paths, and rule configuration.
- Save schema-validated JSON/SARIF per policy.
- Clean up temp/caches **strictly within the job scope**; do not delete shared caches used by other jobs.
- Do not delete real source roots or other projects' repository workspaces.
- If the scanner returns parse/config errors, still clean up and record **SCANNER_ERROR**.

### 19.2. CodeQL

Pay special attention to:
- Failed build/extraction can still leave behind a partial database.
- Failed query analysis can still leave behind an incomplete SARIF file.
- Databases can contain source/project details; enforce appropriate retention.
- Compiler daemons/child processes may outlive the CLI command in some configurations.
- Output databases must not be reused across the wrong revision on CI retries.
- Artifacts must be confirmed to match the run ID and be complete before storage.

**Completed cleanup does not make the analysis successful.** A partial CodeQL database that was cleanly deleted without a full scan must be recorded as `ANALYSIS_INCOMPLETE`.

## 20. Database Fixtures: Transaction Rollback and Real-World Limits

For DAST, "deleting test rows" is rarely straightforward if a request triggers:
- Multiple transactions.
- Kafka/RabbitMQ messages.
- Emails/webhooks.
- Cache updates.
- Materialized views.
- Audit logs.
- Background workers.

### 20.1. Favor Cleanup-Friendly Designs

- Dedicated database/schema per run.
- Fixture IDs and tenant aliases tagged with the run.
- Transactional tests when all side effects reside within an appropriate transaction.
- Approved test database reset/snapshots.
- Never use real customer data.
- Cleanup via APIs/services enforcing business invariants where needed.
- Identifiers and inventory for rows/objects.
- Max size/TTL for test data.
- Never drop an entire database instance when you only own a schema.

### 20.2. Transaction Rollback Does Not Undo Everything

Rolling back a transaction **does not revert**:
- Sent emails.
- External webhooks.
- Messages committed to an external broker.
- Object storage uploads.
- Non-transactional cache updates.
- Side effects from non-transactional processes.

You need fake/sandbox dependencies, outbox semantics, and runbooks. Do not simply add `@Transactional` and assume cleanup is solved.

### 20.3. Safe Path When Data Ownership Is Unknown

If a cleanup script only knows `DELETE FROM orders WHERE created_at >= today`, it could delete someone else's data. Do not run it. Delete only **by dedicated fixture IDs/tenant/run IDs**, use transactions, and verify scope; if ownership cannot be proven, escalate to manual review.

## 21. Queues/Workers: Work Can Continue After the Scan Stops

A request returning `202 Accepted` may merely enqueue a task; workers will keep running after ZAP is canceled.

### 21.1. Async Cleanup Rules

- Stop producers first.
- Record the list of **job IDs** created by the run.
- Cancel/drain only jobs belonging to the run; never purge a shared queue.
- Stop retries per policy.
- Check jobs that already produced side effects.
- Inspect dead-letter queues if present.
- Never equate HTTP client disconnection with worker cancellation.
- Verify workers do not send real emails/webhooks.
- Enforce maximum job counts, concurrency, and deadlines.
- The reaper must be aware of jobs still pending after the scan.

### 21.2. A Well-Isolated Test Queue

You can use:
- Fake queues in unit/integration tests.
- Dedicated queues per test namespace.
- Worker test service accounts.
- Mail sinks instead of real SMTP.
- Payment/webhook sandboxes.
- ID/lease tagging per job.

**Never run a "purge all queue messages" command on a shared broker.**

## 22. Secrets and Test Accounts: Deleting Files Does Not Revoke Privileges

A secret can reside in:
- Environment variables.
- Temp files.
- ZAP sessions/contexts.
- CI logs/errors.
- Container env/history.
- Build caches.
- Cloud secret providers.
- CI artifact uploads.
- Runner memory or process arguments.

### 22.1. Two Control Layers

**Before use:**
- Issue short-lived tokens bound to the exact run.
- Scope least-privilege access to host/role/tenant.
- Restrict egress.
- Avoid passing tokens via command-line arguments where logs/`ps` would expose them if safer alternatives exist.
- Never run fork/untrusted PR code with broad cleanup credentials.
- Never store tokens in resource manifests.

**After use:**
- Revoke/disable tokens via an authorized management API when required.
- Remove temp files and secret mounts per lifecycle rules.
- Verify the token is no longer usable via an **authorized management/audit mechanism**.
- Enforce TTLs; do not depend solely on cleanup hooks.
- Redact tokens in reports and exception logs.
- Revoke dedicated test users if created for the run, without touching shared accounts.

### 22.2. What If the Job Is Killed Before Revocation?

Only **short TTLs at the credential issuer**, lease-linked revocation via the reconciler, or expiring IAM policies limit the exposure. A `finally { revoke() }` inside a dead process **will not run**.

## 23. Cloud/IaC: Destroy Is Not Just About Environment Names

Terraform, Pulumi, CloudFormation, or provider APIs can create:
- VM/container instances.
- Load balancers, public IPs, DNS records.
- Storage, database schemas/instances.
- IAM roles, service accounts.
- Security groups/firewall policies.
- Queues, secrets, and logging resources.

### 23.1. Ensuring Destroy Scope

- Give each run a **separate state/workspace** when required.
- Attach run ID/lease and tags to resources.
- Separate staging accounts/projects from production.
- Scope IAM cleanup by resource tags/namespace if supported by the provider.
- Never use credentials capable of destroying production.
- Reject duplicate or stale state files.
- Check for resources missing from state that succeeded during timeouts.
- Verify all delete operations reach a terminal state.
- Retain audit logs of who deleted what.

### 23.2. Cleanup Must Not Introduce New Risks

A destroy script with broad permissions that accepts resource names from untrusted PR inputs can be abused to delete another team's infrastructure. To prevent this:
- Do not let PRs pass raw resource IDs directly to delete commands.
- Perform server-side owner/lease validation.
- Use allowlists and dedicated cloud accounts.
- Monitor audit trails.
- Disallow wildcard deletions.
- Require dry-run/approval for non-ephemeral resources.
- Never expose CI admin tokens to unreviewed code.

## 24. Race Conditions When Old and New Jobs Overlap

A dangerous scenario:

```mermaid
sequenceDiagram
    participant A as CI run A
    participant B as CI run B
    participant C as Cloud resources
    A->>C: Create resource name staging-test
    Note over A: A is canceled
    B->>C: Reuse staging-test
    A->>C: Cleanup by shared name
    Note over B,C: A may delete B's resource
```

### 24.1. Defenses

- Do not reuse resource names before releasing the lease.
- Use **immutable resource UIDs**.
- Compare **expected owner + UID + environment** at cleanup time, not just at planning time.
- Use conditional delete / compare-and-swap if supported by the provider.
- Protect state transitions through a transactional lease store.
- Block cleanup if the lease has changed owners or the run is still active.
- Use fencing tokens/lease generations so an old job cannot issue commands after losing authority.
- Re-check after deletion: is the resource truly gone, or was a new resource with the same name created?

**An owner check before deletion is insufficient** under time-of-check/time-of-use races; prefer conditional operations and immutable IDs.

## 25. Idempotent Cleanup: Retrying Without Breaking Data

A reconciler may invoke cleanup multiple times because:
- Network timeouts leave deletion success uncertain.
- A job is canceled mid-cleanup.
- Retry policies trigger.
- A reaper runs periodically.
- Events are duplicated.

Desired **idempotency** behavior:
- Resource does not exist → `ALREADY_GONE`, not treated as a fatal error.
- Resource matches owner and exists → request deletion.
- Resource belongs to another owner → `REFUSED_OWNER_MISMATCH`, do not delete.
- Resource deletion pending → wait/poll status, do not issue overlapping deletes against a different resource.
- Transient provider error → retry with backoff and budget.
- Provider permission error → alert, do not retry endlessly.
- Resource TTL expired while run is legitimately active → resolve lease policy/fencing before deleting.
- Repeated cleanup produces no additional side effects.

### 25.1. Retries Must Have a Budget

Avoid infinite loops:
- Maximum attempt count.
- Exponential backoff + jitter where appropriate.
- Hard deadline.
- Per-provider rate limits.
- Alert once budget is exhausted.
- Never escalate privileges just to make cleanup "succeed."

**Unbounded cleanup** can also overload CI/cloud APIs and cause availability issues.

## 26. How Should an Independent Reconciler Operate?

The reconciler is a component living outside the scan job/workflow; it can be a scheduled task inside a resource management service/process.

```mermaid
flowchart TD
    A["Independent cron / controller"] --> B["Read leases and inventory"]
    B --> C{"Lease expired / run terminal?"}
    C -- "No" --> Z["Keep as-is, monitor"]
    C -- "Yes" --> D{"Owner/UID/env valid?"}
    D -- "No" --> Q["Quarantine + alert"]
    D -- "Yes" --> E["Stop producers / revoke ephemeral grants"]
    E --> F["Delete by resource type"]
    F --> G{"Provider confirms deleted?"}
    G -- "Yes" --> H["CLEANED / closed lease"]
    G -- "No" --> I["Bounded retry + orphan alert"]
```

### 26.1. Conditions Before the Reaper Deletes

1. The lease exists and has a trusted owner.
2. The resource was created in an **approved test environment**.
3. The resource UID/label matches the manifest.
4. The run is no longer active per a trusted status source **or** the lease has expired per policy.
5. No valid lease renewal is currently in progress.
6. Producers can be stopped or the old run fenced.
7. The delete operation is in the allowed types list.
8. It is not a shared/protected resource.
9. An audit record and deadline exist.
10. A recovery/escalation path exists if state becomes indeterminate.

### 26.2. Orphan Detection Must Not Depend on CI Artifacts

If the entire runner is lost, local reports/files will not exist. The reaper needs **durable** state, such as:
- A separate lease DB.
- Cloud resource tags.
- Kubernetes labels/annotations.
- Versioned and access-controlled IaC state stores.
- Governance event logs.

Never keep the **sole source of inventory** inside a workspace about to be deleted.

### 26.3. Quarantine When Ownership Is Uncertain

A resource bearing a `test-run` marker without a valid UID/lease could be:
- A legacy resource.
- A mislabeled resource.
- A resource created out-of-band.
- A resource belonging to an active run.

Do not delete it automatically. Record `ORPHAN_SUSPECTED`, restrict access if policy allows, and alert the system owner.

## 27. How Do TTL and Lease Differ?

- **TTL (time to live):** duration after which a resource may be reclaimed per policy.
- **Lease:** temporary usage grant tied to an owner and state, usually conditionally renewable.
- **Heartbeat:** signal that the job is still alive.
- **Deadline:** final cutoff time for a task/run.
- **Retention:** duration for keeping artifacts/evidence after completion, **distinct from environment lifetime**.

### 27.1. Illustrative Lease Lifecycle

```text
CREATED
  -> ALLOCATING
  -> READY
  -> SCANNING
  -> FINALIZING
  -> CLEANUP_REQUESTED
  -> CLEANED_VERIFIED

Error branches:
  ALLOCATING -> EXPIRED -> REAPER
  SCANNING -> CANCELED -> REAPER
  SCANNING -> TIMEOUT -> REAPER
  FINALIZING -> CLEANUP_FAILED -> RETRY/ESCALATE
```

If a job is still active and needs to run longer than its initial duration, **extend the lease within limits** using trusted signals. Never "auto-renew forever" when the runner is making no progress.

### 27.2. Clock Skew and Races

If a CI runner's clock drifts:
- Leases might be marked expired too early or too late.
- The reconciler should use time from the trusted lease management system.
- Cap renewals and avoid trusting timestamps reported by untrusted clients.
- Apply fencing when transitioning state from ACTIVE to EXPIRED.
- Do not delete immediately on a single slow heartbeat without a policy-appropriate grace period.

## 28. Reporting Two Outcomes: Scan Status and Cleanup Status

A pipeline must answer **two independent questions**:
1. Was security assessed completely?
2. Was the environment cleanly reclaimed?

| Scan status | Cleanup status | Conclusion |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | CLEANED_VERIFIED | No findings in scope; resources reclaimed |
| **COMPLETED_WITH_FINDINGS** | CLEANED_VERIFIED | Triage findings; cleanup finished |
| **SCANNER_ERROR** | CLEANED_VERIFIED | Must fix scanner/rerun; do not report security pass |
| **TIMED_OUT** | CLEANED_VERIFIED | Partial/inconclusive; cleanup finished |
| **CANCELED** | CLEANUP_PENDING_REAPER | Inconclusive scan; resources awaiting reclamation |
| **COMPLETED_NO_FINDINGS** | CLEANUP_FAILED | Scan has results, but **operations/pipeline failed** |
| **SCANNER_ERROR** | CLEANUP_FAILED | Two independent issues requiring attention |
| **NOT_RUN** | NO_RESOURCES_CREATED | Job skipped; no scan, nothing to clean |
| **PARTIAL_WITH_FINDINGS** | CLEANED_VERIFIED | Observed findings need triage; unchecked scope remains a gap |

### 28.1. Do Not Turn "Cleanup Passed" into "Security Passed"

A pipeline might:
- Fail to run Semgrep/CodeQL, yet delete temp files cleanly.
- Have ZAP time out, yet clean up the namespace successfully.
- Delete Docker containers, yet leave a corrupted SARIF report.

Never convert this into `0 vulnerabilities` simply because cleanup succeeded.

### 28.2. Do Not Let Cleanup Failure Mask Scanner Findings

Conversely:
- ZAP discovers a critical finding.
- Cleanup fails to delete a queue.
- If the pipeline shows only "cleanup failed," reviewers might miss the finding.

Maintain **two statuses and two tickets/owners when appropriate**; preserve finding evidence and handle orphans separately.

## 29. Scan Integrity Upon Cancellation or Timeout

A report may be empty because:
- Semgrep read 0 files.
- CodeQL failed to extract enough source.
- ZAP failed to complete discovery/authenticated tests.
- The scanner was canceled before writing the file.
- The report parser received partial JSON/SARIF.
- The job accidentally uploaded an old artifact.
- The pipeline caught an error and generated a fake `results: []`.

### 29.1. Do Not "Pad an Empty Report Just to Satisfy a Schema"

Anti-pattern:

```python
# ANTI-PATTERN: scanner errors get turned into 0 findings.
def read_findings_unreliable(path):
    try:
        import json
        with open(path) as f:
            return json.load(f).get("results", [])
    except Exception:
        return []
```

Correct approach:
- Missing/invalid report → `INVALID_REPORT`.
- Scanner did not run → `NOT_RUN`.
- Partial scanner → `INCOMPLETE`.
- Observed findings may still require triage.
- Only `COMPLETED_NO_FINDINGS` when coverage/integrity are sufficient.
- Cleanup state is recorded separately with reaper tracking.

### 29.2. Preserving Reports When Scans Fail

You can retain:
- Redacted scanner stdout/stderr.
- Exit status and error classification.
- Tool version, rules/config, source/target revision.
- Scan start/end timestamps.
- Summary of files scanned/URLs reached.
- Raw findings if parser-valid and permitted by policy.
- Completion/timeout/cancellation degree.
- Artifact hash/run ID.

Never store raw secrets, customer PII, or unbounded HAR files merely for debugging.

## 30. Preventing Accidental Cleanup on Production/Shared Infrastructure

One of the highest risks is not "failing to clean up," but **cleaning up the wrong place**.

### 30.1. Anti-Patterns Never to Use

- `rm -rf /workspace/*` on a shared runner.
- Deleting all Docker images/volumes on a shared host.
- `kubectl delete ns test` when the `test` namespace belongs to multiple teams.
- SQL `DROP DATABASE` when only a schema was allocated.
- Deleting a bucket instead of the run-created prefix.
- Purging an entire broker's queues.
- Deleting shared test accounts used by multiple teams.
- Cleaning up a production deployment because an `ENV` variable was empty or defaulted wrongly.
- Using unrestricted admin credentials for PRs from forks.
- "Force deleting" every resource stuck on a finalizer.
- Continuously retrying deletions when ownership is unknown.

These examples are listed to **recognize and avoid**, not as commands to execute.

### 30.2. Mandatory Guardrails

| Guard | Effect |
| --- | --- |
| Environment allowlist | Prevents targeting production with cleanup |
| Resource UID + owner lease | Prevents deleting another job's resources |
| Dedicated cloud project/account | Reduces blast radius if a script malfunctions |
| Least-privilege cleanup identity | Limits resource types/scopes deletable |
| Exact resource list | Avoids wildcards on generic prefixes |
| Protected resource labels | Prevents deleting shared DBs/namespaces |
| Conditional deletion/fencing | Reduces races across jobs |
| Audit logs | Tracks who deleted what and when |
| Dry-run/manual gate for legacy resources | Prevents unintended data loss |
| Independent verification | Avoids assuming success from a 200 delete response |

**Never trust resource names supplied by an untrusted pull request** if they could cause cleanup to call infrastructure deletion APIs.

## 31. Tiered CI/CD: SAST, DAST, and Cleanup Each Have Distinct Obligations

A workflow can be structured as:

```mermaid
flowchart TD
    A["PR/build"] --> B["Semgrep / CodeQL + unit tests"]
    B --> C{"Static scan integrity?"}
    C -- "Fail" --> X["SCANNER_ERROR + persist evidence"]
    C -- "Pass" --> D["Provision isolated staging with lease"]
    D --> E["Run safe ZAP/API checks"]
    E --> F["Capture sanitized results"]
    X --> G["Cleanup owned resources if any"]
    F --> G
    G --> H{"Cleanup verified?"}
    H -- "Yes" --> I["Publish scan state + clean"]
    H -- "No" --> J["Alert + reaper / escalate"]
    D -. "Runner dies" .-> K["Independent TTL reconciler"]
    E -. "Timeout/cancel" .-> K
    K --> J
```

### 31.1. On Pull Requests

Prefer:
- SAST with Semgrep/CodeQL.
- Unit tests for bounds/authorization logic.
- Fake DB/queue/WebSocket mocks.
- Local ephemeral containers if needed.
- No destructive active DAST.
- No privileged cloud credentials for untrusted code.

### 31.2. On Approved Staging

You can:
- Use leases to provision test namespaces/DB schemas.
- Run ZAP passive and targeted API tests.
- Cap requests/concurrency/timeouts.
- Use test accounts and synthetic data.
- Measure side effects.
- Clean up + verify + reaper.
- Draw conclusions strictly within the executed scope.

### 31.3. In Production

Prefer:
- Source/config reviews.
- Passive observation/telemetry.
- Approved lightweight synthetic tests.
- No active scans producing side effects without a dedicated plan.
- Cleanup must never touch production resources outside a **strictly defined and approved** scope.
- Never use production to rehearse cloud resource deletion scenarios.

## 32. Using Timeouts Properly: Scan, Cleanup, and Total Job Timeouts

A common mistake is setting total job timeout equal to scan duration, leaving no budget for cleanup.

An **illustrative** example:
- Total job: 20 minutes.
- Scan deadline: 12 minutes.
- Evidence capture time: up to 2 minutes.
- Cleanup deadline: up to 3 minutes.
- Buffer: 3 minutes.

This is **not a universal recommended configuration**, merely an example of deliberate time budgeting. If the runner is killed at minute 20, cleanup may still not finish; an external lease TTL remains necessary.

### 32.1. Why `timeout` Alone Is Insufficient

- A client timeout does not stop server work.
- A gateway timeout does not cancel DB queries.
- A job timeout does not revoke tokens.
- A runner timeout can prevent the cleanup step from running.
- A delete API timeout does not tell you whether the resource was deleted.
- A stuck cleanup step itself needs a deadline.

You need **cancellation propagation, bounded cleanup retries, and external TTLs**.

### 32.2. Do Not Blindly Increase Timeouts Forever

If scans repeatedly time out:
1. Check scope and rule sets.
2. Inspect source/extraction/target health.
3. Optimize the scan/adjust resources reasonably.
4. Partition work if permitted.
5. Record partial/incomplete instead of flipping to pass.
6. Never relax resource guardrails just to turn a job green.

## 33. Offline Python Lab: Simulating Lease Reclamation Decisions

The following code **makes no network calls and creates or deletes no cloud resources**. It only tests **decision rules** against synthetic data. Minutes/TTLs are lab examples, not production policies.

### 33.1. Modeling a Resource's Evidence

```python
# training_cleanup_lease.py
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class ResourceLease:
    lease_id: str
    resource_uid: str
    actual_resource_uid: str
    owner_run: str
    requesting_run: str
    environment: str
    isolated: bool
    protected: bool
    expires_at: int
    now: int
    run_active: bool
    fencing_confirmed: bool


ALLOWED_ENV = "isolated-staging"


def cleanup_decision(lease: ResourceLease) -> str:
    # Simulates the gate only; does NOT perform deletion.
    if not lease.lease_id or not lease.resource_uid:
        return "REFUSE_MISSING_IDENTITY"
    if lease.environment != ALLOWED_ENV:
        return "REFUSE_WRONG_ENVIRONMENT"
    if not lease.isolated or lease.protected:
        return "REFUSE_SHARED_OR_PROTECTED"
    if lease.owner_run != lease.requesting_run:
        return "REFUSE_OWNER_MISMATCH"
    if lease.resource_uid != lease.actual_resource_uid:
        return "REFUSE_UID_MISMATCH"
    if lease.run_active and lease.now < lease.expires_at:
        return "KEEP_ACTIVE_LEASE"
    if lease.now < lease.expires_at:
        return "KEEP_NOT_EXPIRED"

    # Lease expired while runner is still active:
    # must fence the old runner before deleting.
    if lease.run_active and not lease.fencing_confirmed:
        return "REQUIRE_FENCING"

    return "ELIGIBLE_FOR_SAFE_CLEANUP"


def valid_lease(**changes):
    data = {
        "lease_id": "lease-demo",
        "resource_uid": "uid-001",
        "actual_resource_uid": "uid-001",
        "owner_run": "ci-1234",
        "requesting_run": "ci-1234",
        "environment": ALLOWED_ENV,
        "isolated": True,
        "protected": False,
        "expires_at": 100,
        "now": 101,
        "run_active": False,
        "fencing_confirmed": False,
    }
    data.update(changes)
    return ResourceLease(**data)


class CleanupLeaseTests(unittest.TestCase):
    def test_expired_owned_resource_is_eligible(self):
        self.assertEqual(
            cleanup_decision(valid_lease()),
            "ELIGIBLE_FOR_SAFE_CLEANUP",
        )

    def test_never_delete_production(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(environment="production")
            ),
            "REFUSE_WRONG_ENVIRONMENT",
        )

    def test_never_delete_shared_resource(self):
        self.assertEqual(
            cleanup_decision(valid_lease(isolated=False)),
            "REFUSE_SHARED_OR_PROTECTED",
        )

    def test_protected_resource_is_not_deleted(self):
        self.assertEqual(
            cleanup_decision(valid_lease(protected=True)),
            "REFUSE_SHARED_OR_PROTECTED",
        )

    def test_owner_mismatch_is_blocked(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(requesting_run="ci-9999")
            ),
            "REFUSE_OWNER_MISMATCH",
        )

    def test_uid_changed_after_check_is_blocked(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(actual_resource_uid="uid-002")
            ),
            "REFUSE_UID_MISMATCH",
        )

    def test_active_lease_is_kept(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(now=99, run_active=True)
            ),
            "KEEP_ACTIVE_LEASE",
        )

    def test_not_expired_is_kept(self):
        self.assertEqual(
            cleanup_decision(valid_lease(now=99)),
            "KEEP_NOT_EXPIRED",
        )

    def test_expired_active_needs_fencing(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(run_active=True)
            ),
            "REQUIRE_FENCING",
        )

    def test_expired_active_and_fenced_is_eligible(self):
        self.assertEqual(
            cleanup_decision(
                valid_lease(
                    run_active=True,
                    fencing_confirmed=True,
                )
            ),
            "ELIGIBLE_FOR_SAFE_CLEANUP",
        )

    def test_missing_lease_id_is_blocked(self):
        self.assertEqual(
            cleanup_decision(valid_lease(lease_id="")),
            "REFUSE_MISSING_IDENTITY",
        )

    def test_missing_resource_uid_is_blocked(self):
        self.assertEqual(
            cleanup_decision(valid_lease(resource_uid="")),
            "REFUSE_MISSING_IDENTITY",
        )


if __name__ == "__main__":
    unittest.main()
```

If learners save `training_cleanup_lease.py` in their own lab:

```bash
python -m unittest -v training_cleanup_lease
```

**Python was not executed during authoring.** The model only decides "whether conditions are met to initiate cleanup." In a real system, you also need:
- Atomic lease state transitions and fencing.
- Re-checking owner/UID **right before deletion**.
- Provider API permissions and conditional deletes.
- Handling already-gone resources.
- Bounded retries, auditing, and alerts.
- Verification of deletion after an eventual-consistency delay.
- Concurrency control across multiple reapers.
- Resource-type-specific grace periods.
- Rejecting timestamps self-reported by untrusted clients.
- Type-appropriate revocation/cleanup for secrets, DBs, and queues.

## 34. Lab Simulating Independent Scan and Cleanup Outcomes

A second exercise checks how to aggregate outcomes **without losing errors**:

```python
# training_cleanup_outcomes.py
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class Outcomes:
    scan_started: bool
    scan_completed: bool
    scan_errors: int
    finding_count: int | None
    cleanup_verified: bool
    cleanup_pending_reaper: bool


def classify_outcomes(o: Outcomes) -> tuple[str, str]:
    if not o.scan_started:
        scan = "NOT_RUN"
    elif not o.scan_completed or o.scan_errors:
        scan = "ANALYSIS_INCOMPLETE"
    elif o.finding_count is None or o.finding_count < 0:
        scan = "INVALID_REPORT"
    elif o.finding_count > 0:
        scan = "COMPLETED_WITH_FINDINGS"
    else:
        scan = "COMPLETED_NO_FINDINGS"

    if o.cleanup_verified:
        cleanup = "CLEANED_VERIFIED"
    elif o.cleanup_pending_reaper:
        cleanup = "PENDING_REAPER"
    else:
        cleanup = "CLEANUP_FAILED_OR_UNKNOWN"

    return scan, cleanup


class CleanupOutcomeTests(unittest.TestCase):
    def test_scan_failed_but_cleanup_ok(self):
        o = Outcomes(True, False, 1, None, True, False)
        self.assertEqual(
            classify_outcomes(o),
            ("ANALYSIS_INCOMPLETE", "CLEANED_VERIFIED"),
        )

    def test_scan_passed_but_cleanup_failed(self):
        o = Outcomes(True, True, 0, 0, False, False)
        self.assertEqual(
            classify_outcomes(o),
            ("COMPLETED_NO_FINDINGS", "CLEANUP_FAILED_OR_UNKNOWN"),
        )

    def test_cancel_keeps_reaper_status(self):
        o = Outcomes(True, False, 0, None, False, True)
        self.assertEqual(
            classify_outcomes(o),
            ("ANALYSIS_INCOMPLETE", "PENDING_REAPER"),
        )

    def test_findings_preserved_with_cleanup_failure(self):
        o = Outcomes(True, True, 0, 2, False, True)
        self.assertEqual(
            classify_outcomes(o),
            ("COMPLETED_WITH_FINDINGS", "PENDING_REAPER"),
        )

    def test_not_run_is_not_clean_scan(self):
        o = Outcomes(False, False, 0, None, True, False)
        self.assertEqual(
            classify_outcomes(o)[0],
            "NOT_RUN",
        )


if __name__ == "__main__":
    unittest.main()
```

In Python supporting union syntax `int | None` (Python 3.10+), this example processes test data only. It **does not prove real cloud cleanup**, but demonstrates that **scanner did not run ≠ no findings** and **cleanup succeeded ≠ security pass**.

## 35. Real-World Scenarios to Analyze

### Scenario A — Semgrep Rule Config Error

`semgrep scan` exits non-zero due to invalid rule YAML, but temp file cleanup succeeds.

**Conclusion:** `SCANNER_ERROR + CLEANED_VERIFIED`. Fix the rule and re-scan; do not record 0 findings.

### Scenario B — CodeQL Java Build Fails Mid-Extraction

A partial database was created; the compiler spawned caches and child processes.

**Conclusion:** Record incomplete scan, clean up run-specific database/build temps, ensure compiler daemons stop; do not delete shared out-of-scope caches.

### Scenario C — ZAP Active Scan Exceeds Time Limit

The job times out before exporting a complete report, and the staging app is still running.

**Conclusion:** Record `TIMED_OUT`, stop issuing requests, clean up ZAP/credentials/fixtures, and use the reaper to handle remaining environment resources; do not recklessly increase load.

### Scenario D — Runner Killed with SIGKILL

Bash `trap EXIT` does not run, leaving a test Kubernetes namespace behind.

**Conclusion:** An external reconciler based on lease TTL and owner UID is mandatory; alert if deletion does not complete.

### Scenario E — Workflow Canceled by a New Commit

Both the old job and the new job use the name `staging-test`.

**Conclusion:** Risk of the old job deleting the new job's environment; switch to per-run resources and fencing.

### Scenario F — Cleanup Always Runs, Yet Tokens Leak in HAR

The uploaded ZAP context/report contains an `Authorization` header even though the container was deleted.

**Conclusion:** Runtime cleanup is not enough; scrub reports/credentials, revoke tokens, and enforce artifact retention.

### Scenario G — DB Transaction Rolled Back, Yet Email Was Sent

DAST called a user-creation API with a real email address; the transaction rolled back, but SMTP already delivered it.

**Conclusion:** External side effect outside the DB. Do not run that test without an SMTP sandbox and recipient cleanup; incident/notification policies may be required.

### Scenario H — Namespace Deletion Pending Due to Finalizer

CI receives a response from `kubectl delete` and marks cleanup as passed.

**Conclusion:** Lacks verification; status should be `DELETE_PENDING`, handled by reconciler/alerts, without destructively stripping finalizers.

### Scenario I — Cleanup Script Deletes Wrong Folder

An empty path variable points `rm -rf` at a shared directory.

**Conclusion:** Fail-closed on empty paths, verify canonical paths and per-run ownership; never run wildcard deletes.

### Scenario J — Scanner Finds a Vulnerability, but Cleanup Fails

ZAP detects a misconfigured header; the test VM fails to delete.

**Conclusion:** Triage the finding **and** open a cleanup incident, preserving both statuses.

### Scenario K — Pipeline Produces `results: []` After Scanner Crash

The report adapter catches an exception and outputs empty JSON.

**Conclusion:** `INVALID_REPORT/SCANNER_ERROR`, not security pass; fix the adapter and preserve logs.

### Scenario L — Cloud Image Continues Incurring Charges

CI halts and loses its local state file; a VM with an owner label remains running.

**Conclusion:** Durable manifests and tag-based reconcilers can locate the resource; track cost/orphan metrics.

### Scenario M — Shared Queue Purged

A DAST cleanup job deletes every message on a shared broker.

**Conclusion:** Incident caused by over-privileged cleanup; clean only run-specific job IDs/queues and restrict permissions.

### Scenario N — Reaper Deletes an Active Run's Resource

Heartbeats are delayed and the TTL expires, even though the worker is still using the resource.

**Conclusion:** Require grace periods, fencing, and atomic lease transitions; never delete based solely on ambiguous wall-clock checks.

### Scenario O — Resource Name Reused

Run B creates a resource with the same name after Run A deletes it; the reaper's API check only inspects the name.

**Conclusion:** Compare UID/generation at delete time and use conditional operations.

### Scenario P — Test User Retained After DAST

ZAP exits, but an admin-role test user remains active with an unchanged password.

**Conclusion:** Cleanup must deactivate/revoke accounts or use per-run short-lived identities; deleting only the container is not enough.

### Scenario Q — Cleanup Step Placed After a Failing Command

A previous GitHub Actions step fails, and cleanup lacks `if: always()`.

**Conclusion:** Job-level cleanup is misconfigured; add `always`/runner teardown **and** an off-runner TTL.

### Scenario R — Entire GitLab Pipeline Canceled

`after_script` fails to finish because the runner is killed.

**Conclusion:** Version/runner dependency is a known limitation; an external scheduler must still clean up expired leases.

### Scenario S — Jenkins Agent Loses Workspace

`post { always }` tries to run a script, but the agent is already dead.

**Conclusion:** An independent finalizer with its own state and credentials is required; workspace scripts cannot save you when the agent no longer exists.

### Scenario T — Report Artifact Deleted Before Upload

Workspace cleanup runs before the SARIF preservation step, causing CI to report a missing report.

**Conclusion:** Save sanitized evidence before local teardown and verify upload; however, do not retain tokens/raw logs past retention policy.

### Scenario U — Cleaned Up, Yet Port Remains Open

The container stops successfully, but a child process is still listening on the host.

**Conclusion:** Process group lifecycle, network/listener healthchecks, and resource verification must be added.

### Scenario V — Provisioning Retry Creates Two VMs

A network timeout after creation triggers a retry; only the second VM is recorded in the manifest.

**Conclusion:** Attach lease tags at creation time; use idempotency tokens and have the reconciler locate resources created during timeouts.

### Scenario W — "Clean," Yet Secrets Persist in Logs

Temp files were deleted, yet CI logs printed the token.

**Conclusion:** File-state cleanup cannot undo emitted logs; apply rotation/revocation and redaction policies.

### Scenario X — Cleanup Failure Masked with `|| true`

The script fails, yet the pipeline always stays green.

**Conclusion:** Require a cleanup status gate, alerts, and retry/quarantine; never swallow errors silently.

## 36. Cleanup Testing Plan Before Production Rollout

A testing program should start with **local unit/integration tests**, never by generating load or killing production runners.

| Test | Simulation | Expected |
| --- | --- | --- |
| U1 | Scan success | Correct resources cleaned up |
| U2 | Scanner exits non-zero | Scan failure preserved, cleanup runs |
| U3 | Failure before provisioning | Uncreated resources are not deleted |
| U4 | Partial provisioning | Reaper detects resource via owner labels |
| U5 | SIGTERM with grace | Cleanup attempts to run within bounded deadline |
| U6 | Simulated SIGKILL/OOM | Reaper reclaims after TTL |
| U7 | Concurrent Runs A and B | Run B's resources are untouched |
| U8 | Resource UID changed | Deletion refused |
| U9 | Target is production | Deletion refused |
| U10 | Shared DB/schema | Instance/bucket not dropped |
| U11 | Provider delete times out | Safe retry, UID verified |
| U12 | Resource already gone | Idempotent success |
| U13 | Cleanup script fails | Cleanup status failed/alerted |
| U14 | Invalid scanner report | `INVALID_REPORT`, not `0 findings` |
| U15 | Token expires | Unusable beyond policy TTL |
| U16 | Queue job not stopped | Not marked cleaned |
| U17 | Report download error during cleanup | Incident/coverage gap preserved |
| U18 | Lease unexpired/run active | Reaper does not delete |
| U19 | Lease expired/run fenced | Reaper may clean up |
| U20 | Same name, different UID | New resource not deleted |

### 36.1. Safe Failure Injection Testing

**No need to shut down real production runners.** You can:
- Mock delete APIs to return timeouts.
- Use fake providers in unit tests.
- Provision a tiny lab container/namespace and simulate process death.
- Use a fake clock to expire TTLs instantly.
- Trigger `CancellationToken` in integration tests.
- Test the reconciler against sample data.
- Use environment allowlists and test accounts.
- Never use shared infrastructure as a failure-injection target.

### 36.2. Passing Criteria Mean More Than "Script Finished"

A cleanup test passes when:
1. Only resources belonging to the run are deleted.
2. No test privileges/tokens remain active beyond policy.
3. Side effects are stopped or recorded and addressed.
4. Other runs' or shared resources are unharmed.
5. Deletion is **verified**, not merely requested.
6. Scan failures are preserved in the report.
7. Cleanup failures raise status/alerts if they occur.
8. TTL/reaper handles cases where the runner fails to run cleanup.
9. Logs/artifacts contain no secrets.
10. Running cleanup twice causes no harm.

## 37. An Operational Cleanup Runbook Template

```yaml
# Internal policy template; NOT a directly runnable configuration.
devsecops_cleanup_runbook:
  scope:
    service: "DEVSECOPS_SAST_DAST"
    allowed_environment: "isolated-staging"
    forbidden_environment: "production"
    resource_ownership:
      required:
        - "run_id"
        - "lease_id"
        - "immutable_resource_uid"
        - "environment"
        - "owner_label"

  scan:
    tools:
      - "Semgrep"
      - "CodeQL"
      - "OWASP ZAP"
    request_budget: "record-approved-values"
    timeout: "record-approved-deadline"
    partial_results: "retain-sanitized-evidence"

  cleanup:
    immediate_hook: "try/finally/trap"
    pipeline_finalizer: "always/post/after_script"
    independent_reaper: "external-scheduler"
    verify_actual_deletion: true
    safe_delete:
      shared_resources: forbidden
      wildcard_delete: forbidden
      production: forbidden
      owner_uid_validation: required
    retry_policy:
      attempts: "bounded"
      backoff: "bounded"
      timeout: "bounded"
    secrets:
      short_lived: required
      revoke_if_created: required
      never_log_values: true

  integrity:
    scan_state: "record-actual-tool-state"
    cleanup_state: "record-actual-provider-state"
    report_run_id: "record-actual-run-id"
    findings: "preserve-even-if-cleanup-fails"
    unknown_is_not_success: true

  alerts:
    orphaned_resource: "notify-platform-owner"
    cleanup_failure: "notify-platform-owner"
    wrong_environment: "block-and-escalate"
    secret_not_revoked: "escalate-credential-risk"
    runner_lost: "reconciler-will-handle-expired-lease"

  evidence_retention:
    raw_har: "restricted-or-delete"
    sanitized_sarif_json: "retain-per-approved-policy"
    credentials: "never-in-artifacts"
    audit_events: "retain-per-approved-policy"
```

This template **does not automatically create a reaper** or implement cloud APIs. You must build the corresponding service/harness, verify permissions, test in a lab, and maintain a recovery runbook.

## 38. Cleanup Monitoring Metrics and SLAs

A trustworthy system should have a dedicated dashboard for **safe lifecycle management**:

| Metric | Question | Risk If Missing |
| --- | --- | --- |
| Resources allocated per run | How many objects does each job create? | No visibility into orphans |
| Active leases | Which runs are still valid? | Reaper deletes prematurely or misses items |
| Expired leases | How many leases are overdue? | Cloud resources live indefinitely |
| Orphaned resources | Resources lacking a valid owner? | Exposure and cost |
| Cleanup success rate | How many runs are verified clean? | False "green CI" |
| Cleanup latency | Time from run terminal state to resource gone? | Unknown TTL effectiveness |
| Cleanup retry count | Provider errors/permissions issues? | Retry storms |
| Reaper backlog | Leases awaiting processing? | Delayed reclamation |
| Credential revocation latency | How long do tokens stay valid? | Credential exposure |
| DB/queue fixture leftovers | Are side effects lingering? | Data/availability risk |
| Scanner incomplete rate | Are many scans failing/canceled? | Insufficient security coverage |
| Secret leaks in artifacts | Are tokens/logs exposed? | Risk persists despite cleanup |
| Wrong-owner delete attempts | Are guards being triggered? | Risk of accidental deletion |
| Resource cost by run | Cost of staging tests? | Unbounded resource usage |

### 38.1. Defining SLOs Based on Real Resources

Example policy (**not a universal standard**):
- Zero Internet-exposed test resources beyond lease TTL.
- Cleanup of small resources verified within a short window after run termination.
- Large orphans/unrevoked credentials trigger immediate alerts.
- Reaper throughput and recovery time are monitored.

Concrete thresholds must reflect architecture, provider latency, and risk. **Never claim zero orphans solely from clean-looking CI reports.**

## 39. Post-Incident Operations Summary After a Cleanup Failure

When an uncleaned resource is discovered:
1. **Identify the resource type and owner** via inventory/labels/cloud audit logs.
2. Assess whether there is Internet exposure, credentials, sensitive data, or worker/queue side effects.
3. Prevent new impact within authorized bounds (e.g., revoke tokens/stop producers).
4. Check whether the resource belongs to a still-active run.
5. Verify UID/scope and deletion authorization.
6. Reclaim via a specific runbook; do not perform broad deletions.
7. If deletion has not completed, track provider/queue/finalizers and alert.
8. Preserve sanitized logs and scanner findings.
9. Classify the root cause: trap didn't run, timeout, permission, race, missing manifest, config drift.
10. Add a unit/integration test for the observed failure mode.
11. Review leases/resources sharing the same pattern.
12. Re-verify security controls (secrets, egress, network).
13. Record discovery time, reclamation time, impact, and owner.
14. Fix CI/reconciler before re-enabling tests with similar side effects.

**Never delete data to conceal an incident**; retention and auditing must follow policy and applicable obligations.

## 40. Exercise: Designing a Fault-Tolerant Cleanup Pipeline

Suppose a Spring Boot application has the following components:
- Java source, built with Maven Wrapper.
- CodeQL creates a database after build; Semgrep scans Java.
- Ephemeral staging on Kubernetes.
- Dedicated `ci_<run>` database schema.
- Queue and SMTP sandbox.
- ZAP proxy container running passive and targeted API tests.
- CI capable of canceling jobs when a new PR arrives.

### 40.1. Designing Required Conditions

| Component | Before Scan | On Scan Fail/Cancel | On Cleanup Verification |
| --- | --- | --- | --- |
| Source checkout/CodeQL DB | Record revision, temp path | Clean up job-specific DB/cache | No run-owned temp DB remains |
| Semgrep | Rule path, file scope | Preserve scanner errors | No temp secrets; accurate report status |
| ZAP | Context, test token, request budget | Stop scans, keep sanitized errors | Proxy has no remaining listener/process |
| Kubernetes test namespace | Create per-run, labels/UID | Finalizer + lease-based reaper | Namespace gone, external resources checked |
| DB schema | Dedicated creation, IDs/owner | Cancel producers, clean schema | Run's schema gone |
| Queue/worker | Fake/sandbox, job IDs | Stop per-run retries/jobs | No pending tasks belonging to run |
| Email/webhook | Sandbox endpoint | Do not send real traffic | Verify sink per run |
| Credentials | Short-lived, alias | Revoke or let TTL expire | Token expired per policy |
| CI evidence | Report redaction plan | Capture partial + error status | Artifact matches run, no tokens |
| Reconciler | Independent lease store | Scan expired leases | Audit log and CLEANED status |

### 40.2. Self-Check Questions

1. Why can't `if: always()` replace an external reaper?
2. When a job receives SIGKILL, which cleanup hooks definitely do not run inside that process?
3. Why does a namespace name need both a run ID **and** a resource UID?
4. If the scanner fails but cleanup passes, what is the analysis status?
5. If Semgrep passes but cleanup accidentally deletes a shared volume, can the pipeline be called successful?
6. Why must findings be preserved even if teardown fails?
7. When a delete request returns 200, what else must be verified?
8. If ZAP loses its session and reports 0 alerts, does successful cleanup make the scan result valid?
9. What must never be stored in manifests/logs?
10. Why can't a database rollback undo emails/webhooks?
11. If the reaper sees an expired lease while the run has a valid heartbeat, how should it proceed?
12. Can resource ownership be verified solely from a name prefix?
13. Why shouldn't `docker system prune` be run on a shared runner?
14. What must be implemented if a runner is killed before revoking a cleanup token?
15. What limits do cleanup retries need to avoid becoming a load incident?
16. When a pipeline rolls back from a fixed image to an older image, how does cleanup relate to security findings?

### 40.3. Reference Answers

1. The runner/coordinator can die; internal hooks lose their chance to execute.
2. `trap`/`finally` inside the SIGKILLed process.
3. Names can be reused; UID/lease verifies true ownership.
4. `SCANNER_ERROR` or `ANALYSIS_INCOMPLETE`, cleanup `CLEANED_VERIFIED`.
5. No; that is a cleanup incident/data risk.
6. Findings still exist even if resource teardown fails.
7. That the provider confirms the resource is truly gone and no external side effects remain.
8. No, that is an authentication coverage gap.
9. Raw tokens/passwords/cookies/PII.
10. Side effects outside the same transaction have already occurred.
11. Check lease/heartbeat/fencing; do not delete hastily.
12. No, prefixes do not prove ownership.
13. It can delete resources belonging to other jobs.
14. Short-lived credentials and lease-linked external revocation.
15. Attempts, backoff, deadline, rate limit, and alerts.
16. Resource cleanup is separate; meanwhile, a rollback can **reintroduce vulnerabilities**, so the security owner must triage.

## 41. Checklist: Before, During, and After Every Scan

### Before Provisioning

- [ ] Target/environment/cluster/account is on the allowlist, never confused with production.
- [ ] An owner and approval exist for scans with side effects.
- [ ] Lease ID, run ID, UID, and resource inventory are stored durably.
- [ ] TTL and an external reconciler **independent of the CI runner** exist.
- [ ] Cleanup IAM cannot delete shared/protected resources.
- [ ] Created resources carry labels/annotations from provisioning time.
- [ ] DB, queue, storage, SMTP, and webhooks are genuinely isolated.
- [ ] Secrets are short-lived with a revoke/expiry path.
- [ ] Request/time/concurrency budgets, stop conditions, and cleanup deadlines are set.
- [ ] Redaction/retention plans exist for logs, SARIF, JSON, and HAR.
- [ ] Tests/rollbacks exist for partial provisioning and idempotency.

### During Scanning

- [ ] Semgrep/CodeQL exit codes, rules, and source/extraction coverage are tracked.
- [ ] ZAP scope, principal, role/tenant, and stage completion are checked.
- [ ] Active DAST is halted if sessions fail or monitoring is lost.
- [ ] Each newly created resource/job is recorded in the manifest with its real UID.
- [ ] No shared-name resources are created across multiple CI runs.
- [ ] Provisioning is not retried unboundedly after timeouts.
- [ ] Scan cancellation signals and producer-stop mechanisms are available when needed.
- [ ] Test accounts and synthetic data are used; out-of-scope services are untouched.
- [ ] Scan results and errors are recorded separately from cleanup state.
- [ ] Fake empty reports never mask scanner errors.

### On Completion or Cancellation

- [ ] In-process hooks run cleanup if given the chance.
- [ ] Pipeline `always/post/after_script` is configured properly **with its limits understood**.
- [ ] New requests/jobs are blocked before resource teardown.
- [ ] ZAP proxies/browsers/workers are stopped and in-flight tasks evaluated.
- [ ] Test tokens are revoked/expired without logging their values.
- [ ] Only the run's fixtures/schemas/namespaces/prefixes are cleaned up, never shared ones.
- [ ] Sanitized findings and error logs are saved per retention policy.
- [ ] Cleanup has a deadline and bounded retries.
- [ ] Provider confirms the resource is gone; not just "delete requested."
- [ ] If the runner dies, the external reaper takes over via lease/TTL.
- [ ] Cleanup failures generate tickets/alerts with an owner.
- [ ] Failed scans **are still reported as failed** even when cleanup succeeds.
- [ ] Successful scans with failed cleanup **must not report the environment as clean**.

### After Completion

- [ ] Verify no namespaces/VMs/containers/processes/ports remain from the run.
- [ ] Check for leftover DB/schemas, queue jobs, and outbound side effects.
- [ ] No test secrets/tokens/credentials outlive policy.
- [ ] Artifacts match the run and revision and contain no tokens/PII.
- [ ] Cleanup logs include run ID, UID, actions, timestamps, and verification.
- [ ] Reaper backlog and expired leases are monitored.
- [ ] `0 findings` from a partial scan is never used as a security pass.
- [ ] Remediation exists for cleanup failures and CI race conditions.
- [ ] Regression tests cover encountered failure modes.
- [ ] Cleanup permissions are never expanded as a "quick fix" when an owner is missing.
- [ ] Subsequent full scans and test resources do not depend on old orphans.

### Key Takeaways

- **Cleanup must run on both scan success and failure**, yet `finally`/`trap`/`always()` **cannot guarantee execution** after SIGKILL or a runner crash.
- **Lease + TTL + independent reconciler** is the final reclamation mechanism when in-process and pipeline hooks fail to execute.
- **Owner/UID/environment validation before deletion** is just as critical as whether cleanup runs; accidentally deleting shared resources is more dangerous than an orphan.
- **SAST (Semgrep/CodeQL)** must clean up builds/temps/databases while preserving scan integrity; **DAST (ZAP)** must stop requests/workers and handle sessions and side effects.
- **Scan outcome and cleanup outcome are two independent axes**: scanner error + cleanup pass is still an incomplete analysis; scanner pass + cleanup fail is still an operational incident.
- **Cleanup is more than deleting containers**: tokens, queues, databases, object storage, logs/artifacts, and external integrations each have their own lifecycles.
- **Never use destructive cleanup to test correctness.** Verify with small unit/fake-provider/integration tests on owned lab resources.
- **A good pipeline leaves verifiable results behind—not uncontrolled resources.**
