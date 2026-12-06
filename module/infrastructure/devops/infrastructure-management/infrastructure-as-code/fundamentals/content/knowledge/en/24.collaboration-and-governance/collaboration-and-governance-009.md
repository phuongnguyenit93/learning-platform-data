# Identifying Anti-Patterns: Persistent Manual Edits, Oversized Shared State, and Non-Idempotent Scripts

Infrastructure as Code (IaC) enables describing infrastructure in code, reviewing changes, and recreating environments through controlled workflows. However, a repository full of Terraform files or a passing pipeline does not automatically prove good IaC design. As systems grow, symptoms like persistent manual edits, a single shared state spanning too many components, and deployment scripts that cannot be safely re-run often signal underlying issues in ownership boundaries, change workflows, or automation design.

These symptoms frequently reinforce one another. A team makes a direct edit in the cloud during an incident; the manual change is never brought back into code; the next plan detects drift and threatens to overwrite the fix. To avoid conflicts, the team creates ad-hoc wrapper scripts or piles more resources into one large state. Over time, only a few engineers know the execution order, teams block one another waiting on locks, and deployments become unpredictable.

This article helps identify these three warning signs, understand the risks behind them, and select appropriate improvements. The goal is to bring changes back into a workflow with clear owners, reviews, repeatable execution, and recovery paths when failures occur.

## Three Warning Signs to Watch For

| Symptom | Common Manifestation | Underlying Design Issue |
|---|---|---|
| Persistent manual edits | Console changes become routine operations; IaC code diverges from reality | Missing workflow to reconcile changes to code, unclear ownership, unhandled drift |
| Oversized shared state | One state holds unrelated apps, environments, or resource groups | Huge blast radius, hard-to-split access, lock contention, hard-to-review plans |
| Hard-to-rerun scripts | Scripts work once, depend on local machine state or manual sequencing | Missing idempotency, unclear inputs, lack of pre/post checks, unsafe error handling and retries |

Not every manual operation, large state, or imperative script is wrong in all cases. An emergency change may require direct action; a centralized state may suit a small stack; a script may be the right tool for tasks a provider does not yet support. What must be evaluated is frequency, blast radius, traceability, repeatability, and coordination cost.

## Anti-Pattern 1: Persistent Manual Edits and Normalized Drift

### Operational Symptoms

Several warning signs are easy to spot:

- Engineers routinely edit security groups, IAM policies, DNS, database parameters, or instance sizes directly in the cloud console.
- Manual edits are noted in chat or tickets without commits updating IaC.
- Terraform plans continuously propose reverting previous manual fixes.
- Teams increasingly add `ignore_changes` just to hide drift from plans.
- Only the engineer who made the original change knows why an attribute differs from configuration.
- Dev, staging, and production differ because each environment has been patched separately.
- Rebuilding an environment fails to match production because many adjustments exist only outside the repository.

A one-off emergency manual edit is not automatically a design flaw. Risk arises when there is no step to record, review, and reconcile the change back into the authoritative configuration source. At that point, the cloud becomes the store of actual state while Git describes an outdated state.

### What Is Drift?

Drift is the difference between the desired configuration described in IaC and the actual state of resources. Drift can occur because:

- An operator edits directly in the console or CLI.
- Another script or pipeline modifies the same resource.
- An autoscaler or controller updates dynamic attributes.
- Cloud services automatically adjust defaults or metadata.
- An apply fails partially after completing a subset of changes.
- A provider or API returns data differing from declared configuration.

Not every difference needs to be eliminated. Distinguish unintended drift from attributes legitimately managed by another controller. For instance, IaC can manage autoscaling configuration while the autoscaler adjusts instance counts within bounds. Good design explicitly specifies which system owns each attribute.

### Risks When Manual Edits Become the Primary Workflow

**Loss of reproducibility:** configuration in Git is no longer sufficient to rebuild environments. A new environment may lack manually applied rules or parameters.

**Difficult reviews and audits:** changes lack pull requests, commits, or plans tied to approvers. During incidents, teams cannot trace where a change originated.

**Unintended overwrites:** the next `terraform apply` can reset attributes to coded values or replace resources. Operators think they are deploying a minor change while inadvertently reverting a critical fix.

**Cross-environment divergence:** each environment accumulates its own history of manual edits, rendering staging tests unrepresentative of production.

**Security risks:** broad console permissions and unreviewed actions can open public access, grant overly permissive IAM policies, or disable logging without oversight.

### Handling Manual Edits Under Control

When an emergency change is needed, immediately record the resource, attribute, before/after values, reason, executor, and timestamp. Once stabilized:

1. Read the actual configuration from APIs or inventory tools.
2. Compare against HCL and state to pinpoint exact drift.
3. Determine whether the change is a long-term desired state or a temporary measure.
4. If keeping the change, update IaC code through a pull request and review.
5. If temporary, record expiration, owner, and a reversion plan.
6. Run a plan to confirm code, state, and live resources are aligned.
7. Archive evidence and update runbooks so future occurrences avoid out-of-band fixes.

Never run `apply` immediately upon spotting drift without reading the plan. The plan may contain more actions than the recent edit, particularly if code is stale or state has other divergences.

### Scoping `ignore_changes` Appropriately

Terraform's `ignore_changes` lifecycle meta-argument is useful when an attribute is intentionally managed by another system. For example, an autoscaler updates instance counts after Terraform creates the initial configuration.

```hcl
resource "aws_autoscaling_group" "application" {
  name                = "catalog-api"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 3
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

This example is appropriate only if the autoscaling controller truly owns `desired_capacity` after resource creation. It must not be used to mask general drift or avoid dealing with confusing plans. Every ignored attribute needs an owner, rationale, alternative controls, and detection for when the external controller stops working.

## Anti-Pattern 2: Oversized Shared State

### Large State Is Not Just a File Size Issue

Terraform state stores mappings between resource addresses and live objects, along with metadata Terraform needs to manage them. A state can hold many resources without issue if they belong to one management unit with tightly coupled lifecycles. Problems arise when one state bundles independent components simply because they share a repository or were created together.

Example of a single state containing:

- Shared networking across multiple products.
- Production and staging databases.
- Infrastructure for multiple application teams.
- IAM roles for multiple business units.
- Monitoring, DNS, and workloads with different release cadences.

In this setup, a minor change in one component may require read/write access to the entire state, get blocked by another pipeline, or produce a plan too long to review safely. A bug in the root module can also affect numerous unrelated components.

### Signs State Has Outgrown Reasonable Boundaries

- Teams wait on each other due to state locks even when modifying different resources.
- One application's pipeline holds write permissions to state containing another application's resources.
- A plan generates numerous changes unrelated to the ticket being addressed.
- Plan/apply durations grow steadily with resource count.
- Editing one module forces applies across multiple environments or services.
- Unclear which team owns a resource or who has approval authority.
- State backup and restore become risky because one state holds multiple business units.
- Backend errors, state corruption, or operator mistakes carry massive blast radius.

State locks prevent concurrent writes to the same state. If teams frequently wait on locks, it may signal that the state bundles independent units of change. However, lock contention can also stem from overlapping pipeline runs or slow applies; measure before splitting state.

### Blast Radius and Ownership Boundaries

Blast radius is the scope of systems impacted if a change or incident occurs. Large states expand blast radius because many resources sit within one state unit, sharing permissions, locks, and deployment workflows.

State boundaries should be based on:

- Resource lifecycle: are resources typically created, modified, and destroyed together?
- Ownership: does the same team operate and approve them?
- Sensitivity: must production permissions, data, or security boundaries be isolated?
- Change frequency: do components have independent release schedules?
- Dependencies: do they require strict apply ordering?
- Recoverability: can they be backed up, restored, and investigated independently?
- Lock contention: do they routinely block unrelated changes?

Do not split state merely by resource count or file size. Two resources may belong in the same state if they share tight lifecycle and ownership; conversely, even a small state should be split if it contains resources from two distinct permission domains.

### Risks of Oversized State

**Overly broad permissions:** a pipeline needing to update an app may require write access to state holding critical networking or databases.

**Locking and queuing:** independent changes get serialized behind a single state lock.

**Unreadable plans:** reviewers must sift through unrelated resources to isolate real impact.

**Complex recovery:** restoring state affects multiple teams and can revert bindings for unrelated components.

**Hidden dependencies:** modules reading outputs within the same state or referencing internal resource addresses make future splitting harder than expected.

**Expanded blast radius:** a mistake in the root module or an under-reviewed plan can disrupt multiple services.

## Choosing Appropriate State and Module Boundaries

### Distinguishing Modules from State

Modules are a way to organize and reuse configuration. State is where mappings and management status for a deployment live. One repository can contain many root modules and many states; one module can be called by multiple root modules.

Splitting code into modules does not automatically split state. Conversely, one root module can call several child modules while keeping a single state. When trying to reduce permission scope, lock contention, or blast radius, evaluate state and backend boundaries rather than just splitting HCL files.

### Common Partitioning Patterns

A structure can be divided by environment and ownership unit:

```text
infrastructure/
  foundation/
    network/       -> dedicated state
    identity/      -> dedicated state
  platform/
    observability/ -> dedicated state
    shared-data/   -> dedicated state
  applications/
    catalog/       -> dedicated state per environment
    billing/       -> dedicated state per environment
```

This is an example only. You do not need a separate state for every folder. Choose boundaries so components can change, be approved, and recover independently while dependencies pass across clear interfaces.

### Keeping Cross-State Interfaces Small and Stable

When state is split, components need to share values like VPC IDs, subnet IDs, DNS zone IDs, or endpoints. Publish only needed outputs with stable formats and controlled read access.

Avoid having a module read an entire remote state solely to extract a few values. Remote state data sources can expose more outputs than consumers need, depending on backend and access configurations. Use a registry/config store or narrower output-publishing mechanism when appropriate.

An output interface should answer exact consumer needs—such as `private_subnet_ids` or `database_endpoint`—instead of exposing the whole state. Never put secret values in shared outputs; publish secret ARNs or identifiers and let workloads fetch values using their own permissions.

### Avoiding Circular Dependencies

If state A needs outputs from B and state B needs outputs from A, deployment workflows deadlock cyclically. Establish a common foundation or authoritative data source to break dependency cycles. Extract foundational resources into a base state so application states consume outputs unidirectionally.

### When Should One State Be Kept?

Keeping a shared state can make sense when:

- Resources have tightly coupled lifecycles and usually change together.
- They share the same owning team, sensitivity tier, and approval workflow.
- Dependencies must be evaluated in a single plan to assess full impact.
- State size and deployment duration stay within operational limits.
- Lock contention is low and access permissions remain controllable.

A large state is not automatically an anti-pattern. What matters is the degree of coupling among resources and the coordination overhead the state imposes.

## Splitting State Safely

Splitting a state managing live resources is a high-risk operation. It requires backups, freezes, and explicit mappings.

### Preparation

1. List existing resource addresses and remote IDs.
2. Identify resource groups belonging to each new state and dependencies among them.
3. Configure backends, keys, workspaces, permissions, and locks for each new state.
4. Confirm new modules/configurations match required providers and versions.
5. Back up the old state and verify the backup can be read/restored.
6. Pause pipelines capable of applying to the state during the move.

### Moving Bindings

There are multiple ways to move resources between states depending on Terraform version and setup. Between Terraform states, `terraform state mv` with appropriate source and destination states or controlled state pull/push procedures can be used. Consult documentation for your Terraform version and perform the migration inside a change freeze window.

Conceptual example moving a resource address within the same state:

```bash
terraform state mv \
  'aws_s3_bucket.logs' \
  'module.logging.aws_s3_bucket.logs'
```

The command above updates the address within the current state; it does not move the resource to another backend. When splitting into another backend/state, use a binding-transfer workflow between both states, verify both source and destination, and ensure no two states manage the same remote object simultaneously. Never copy state files with ordinary file tools when backends manage dedicated locks/versioning.

### Post-Split Verification

For each new state:

- Confirm backend, key, workspace, and lock.
- Verify resource addresses map to the exact remote IDs.
- Run a plan and investigate any update, replace, or destroy actions.
- Check consumer outputs and dependencies.
- Confirm the old state no longer holds bindings it does not own.
- Re-enable apply permissions only after confirming one authoritative writer per resource.

Do not delete the old state backup immediately after splitting. Retain it per approved retention policy to support investigation and recovery.

## Anti-Pattern 3: Scripts That Cannot Be Safely Rerun

### Real-World Symptoms

- A script succeeds the first time, then fails the second time because resources already exist.
- Rerunning requires deleting files, resetting databases, or manually deleting resources.
- Engineers must remember to run script A before script B before script C.
- Output depends on current working directory, environment variables, or local files on the author's machine.
- The script does not verify account, region, project, or environment before modifying things.
- A command fails mid-way without indicating which steps completed.
- Retries risk creating duplicate records, users, keys, or resources.
- Lacks structured logs, clear exit codes, or dry-run mode.
- The script uses personal credentials or broad privileges stored locally.

A script that is hard to rerun usually lacks idempotency, an input contract, and execution state tracking.

### What Is Idempotency?

An idempotent operation can be executed repeatedly with the same inputs without altering final state once the desired state is reached. For instance, "ensure the bucket has versioning enabled" can run many times; on subsequent runs, if versioning is already enabled, it creates no extra resources or unnecessary changes.

Conversely, commands like "create another new bucket" or "add another user" may produce different results on each run. Those are non-idempotent unless guarded by state checks or deduplication keys.

Declarative IaC naturally targets desired state and computes change plans. Imperative scripts must explicitly implement state checks, conditions, retries, and error handling to achieve comparable safety.

### Why Scripts Fail to Rerun Safely

**No current-state checks:** scripts assume resources do not exist yet or always start from a clean slate.

**No input contract:** values are pulled implicitly from local laptops, local files, or undocumented shell variables.

**No concurrency handling:** two jobs create the same resource or update the same file/state concurrently.

**No transactions or checkpoints:** mid-run failures leave partial state, and reruns do not know where to resume.

**No distinction between transient and permanent errors:** retrying permission or config errors never helps; retrying a request that succeeded despite a dropped response can create duplicates.

**Time or environment dependencies:** scripts use `latest`, download unpinned binaries, or depend on unstable resource listing orders.

**Missing post-execution checks:** scripts return exit code 0 without confirming the desired state actually exists.

## Improving Scripts for Safe Reruns

### Define Explicit Inputs

Every script needs an input contract:

- Environment, account/project, and region.
- Resource or target object to manage.
- Tool versions and dependencies.
- Execution identity and least-privilege permissions.
- Timeouts, retry policies, and operation limits.
- Config file paths and secret rules.
- Behavior when the object already exists or a step is already complete.

Validate inputs before making changes. If the environment is invalid or the account is wrong, fail with a clear error instead of falling back to defaults.

### Check State Before Acting

Instead of immediately calling creation APIs, the script should query current state and branch accordingly:

```text
Read inputs and verify target
          |
          v
Read resource state
          |
          +-- Already in desired state --------> Exit successfully
          |
          +-- Does not exist ------------------> Create resource
          |
          +-- Exists with differences ---------> Controlled update
          |
          +-- State unknown -------------------> Stop and investigate
```

Do not treat every "not found" error as proof you can create a resource; errors can stem from the wrong account, wrong region, or missing permissions. Distinguish query failures from actual resource non-existence.

### Use Conditions and Concurrency Locks

If APIs support idempotency tokens or conditional requests, use them to prevent duplicates. For shared resources, use appropriate locks or concurrency controls. A local lock file does not protect multiple runners on different machines.

### Handle Retries Deliberately

- Retry transient network errors, throttling, or recoverable service errors.
- Use exponential backoff and jitter.
- Set maximum retry counts and timeouts.
- Never infinitely retry authentication, authorization, or invalid input errors.
- For requests that might have succeeded despite a lost response, inspect state before resending.
- Log request IDs and operation IDs for investigation.

### Use Checkpoints for Multi-Step Workflows

If a script executes multiple dependent steps, record completed steps and output state. Checkpoints must be stored in a controlled, recoverable location rather than relying on shell variables that vanish when a terminal session closes.

On rerun, the script checks both the checkpoint and actual state before skipping steps. Never trust a checkpoint blindly, as resources could have been modified manually after the checkpoint was written.

### Bash Example with State Verification

The following snippet illustrates avoiding bucket creation if the bucket already exists in the expected account where the caller has check permissions. Adapt to actual environment ownership and APIs:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${BUCKET_NAME:?BUCKET_NAME is required}"
: "${AWS_REGION:?AWS_REGION is required}"

EXPECTED_ACCOUNT="333333333333"
ACTUAL_ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"

if [[ "$ACTUAL_ACCOUNT" != "$EXPECTED_ACCOUNT" ]]; then
  echo "Refusing to continue: unexpected AWS account" >&2
  exit 1
fi

if aws s3api head-bucket --bucket "$BUCKET_NAME" 2>/dev/null; then
  echo "Bucket already exists; verify ownership and configuration before continuing."
else
  aws s3api create-bucket \
    --bucket "$BUCKET_NAME" \
    --region "$AWS_REGION"
fi
```

This example checks only existence and the calling account; it does not prove the bucket belongs to the right organization or matches desired configuration. `head-bucket` can error due to missing permissions or cross-account ownership. In practice, verify owner, region, encryption, public access, versioning, and policies before deciding to skip or update. Bucket creation syntax also varies by region and API; use the syntax appropriate for the target region.

Safe scripting is not just adding `set -e`. It requires clear design for state, preconditions, permissions, retries, concurrency, and post-run verification.

## Choosing Between Declarative IaC and Imperative Scripts

Not every task needs to be written as a Terraform resource block. Scripts are appropriate for bootstrapping, data migrations, one-off tasks, or APIs not yet supported by providers. However, scripts still require lifecycle management and controls as part of the system.

| Need | Typically Suitable Tool | Notes |
|---|---|---|
| Declaring cloud resources and desired state | Terraform or equivalent IaC tool | Use plans, state, providers, and reviews |
| Configuring OS to desired state | Ansible/Puppet/Chef or image builds | Clarify ownership alongside cloud IaC |
| One-time bootstrap | Script with explicit inputs and checkpoints | Run via pipeline, archive logs, verify postconditions |
| Data migration | Migration tool or dedicated job | Include backups, checkpoints, retries, and integrity checks |
| Periodic API tasks | Idempotent job/service | Include locks, auditing, timeouts, and monitoring |
| Cross-system orchestration | Pipeline/workflow engine | Declare dependencies, retries, and per-step state |

Scripts should not silently replace Terraform for managing the same resource. If a script must modify an attribute of a Terraform-managed resource, determine whether it is a temporary change, an attribute owned by another controller, or an ownership design flaw needing correction.

## How the Three Issues Amplify Each Other

A common failure loop unfolds as follows:

```text
Manual cloud edit for a quick fix
              |
              v
IaC code is not updated
              |
              v
Terraform plan detects drift
              |
              v
Add ignore_changes or ad-hoc patch script
              |
              v
State and scripts accumulate confusing logic
              |
              v
Multiple teams edit one oversized state
              |
              v
Lock contention, hard-to-coordinate applies
              |
              v
Teams continue manual edits to avoid waiting
```

Breaking this loop requires more than rewriting scripts or splitting state. You must establish an authoritative configuration source, assign a single writer per scope, reconcile emergency changes back into code, and reduce cross-team dependencies.

## Maturity Assessment Framework

Each anti-pattern area can be evaluated across four levels to prioritize improvements:

| Level | Manual Edits and Drift | State and Ownership | Scripts and Automation |
|---|---|---|---|
| 1 — Manual | Frequent console edits without complete records | Shared state, unclear owners | Scripts run from memory without safe retries |
| 2 — Recorded | Tickets exist, yet IaC updates are inconsistent | Backend/locks exist, though boundaries are blurry | Parameterized, yet dependent on personal machines |
| 3 — Controlled | Emergency changes follow code reconciliation workflows | State split by ownership and dependencies | Scripts have inputs, idempotency, logs, and post-checks |
| 4 — Verifiable | Drift detected and resolved within SLAs | Permissions, locks, backups, and state interfaces controlled | Pipelines include tests, bounded retries, checkpoints, and audits |

This is a reference self-assessment framework, not compliance certification. A team may be mature in state management while weak in drift or scripting; evaluate each dimension separately.

## Prioritized Improvement Roadmap

### Phase 1: Stop Ongoing Risks

- Identify production resources frequently edited manually.
- Record and review existing manual changes.
- Halt overlapping pipelines/scripts writing to the same resources.
- Back up state before editing or splitting state.
- Add alerts for plans containing unexpected destroy/replace actions.
- Audit scripts for duplicate resource creation on retries.

### Phase 2: Clarify Ownership

- Assign owners for every state, module, and resource group.
- Specify which controller owns each dynamic attribute.
- Standardize how outputs pass between states.
- Restrict read/write permissions by team and environment.
- Reconcile emergency changes into pull requests once systems stabilize.

### Phase 3: Refactor

- Split states by lifecycle, blast radius, and ownership.
- Trim unnecessary outputs and remote state dependencies.
- Convert one-off scripts into workflows with inputs, checkpoints, and idempotency.
- Pin tool and dependency versions.
- Build tests for policies, scripts, and shared modules.

### Phase 4: Measure and Continuously Improve

- Track drift rates and drift resolution times.
- Measure state lock wait times and plan/apply durations.
- Monitor script retry counts, partial failures, and rerun success rates.
- Audit apply permissions and out-of-pipeline actions.
- Review exceptions, `ignore_changes`, and ownerless resources.
- Rehearse state recovery and failed deployment remediation.

## Early-Warning Metrics

| Metric | Warning Signal | Interpretation |
|---|---|---|
| Drift findings over time | Steadily rising or repeating on same resources | Likely manual edits or competing controllers |
| Time from emergency change to commit | Lengthening | Actual infrastructure and source code are out of sync |
| Plans with out-of-ticket actions | High | State/root module too broad or changes not isolated |
| State lock wait time | Rising and blocking multiple teams | May need state splitting or pipeline coordination |
| Plan/apply duration | Growing over time | Large state, heavy dependencies, or slow provider calls |
| Resources per state | Growing rapidly | Signal only; evaluate ownership and lifecycle |
| Script rerun success rate | Low | Script is non-idempotent or lacks checkpoints |
| Manual intervention rate | High | Automation lacks features or workflow is too cumbersome |
| Count of `ignore_changes` and exceptions | Growing unreviewed | Drift may be hidden rather than resolved |
| Writers per resource | Greater than one | Risk of collisions and ping-ponging changes |

Never optimize a single metric in isolation. Reducing state count lowers operational overhead yet increases blast radius; splitting state too aggressively creates complex dependencies and pipelines. Use multiple metrics alongside operational evidence to make decisions.

## IaC Design Review Checklist

### Manual Edits and Drift

- Are any production changes routinely made outside IaC?
- Do emergency changes have tickets, owners, timestamps, and code-reconciliation steps?
- Do scheduled plans detect drift, and does someone resolve them?
- Does every `ignore_changes` have a reason, owner, and check for the external controller?
- Are multiple pipelines or users writing to the same resource?
- Are environments built from the same code source and managed inputs?

### State and Ownership

- Does every state have a clear owner, backend, key, and workspace?
- Do resources within a state share compatible lifecycles and approval workflows?
- Is there lock contention or do plans include many unrelated changes?
- Are state read/write permissions scoped by team and environment?
- Are cross-state outputs minimal, stable, and free of secrets?
- Are state backups, retention, and recovery workflows verified?
- Are any resources managed by multiple states or multiple tools?

### Scripts and Automation

- Are inputs, dependencies, versions, and targets explicitly declared?
- Can scripts rerun without creating duplicates or repeating side effects?
- Do scripts distinguish transient, permission, and configuration errors?
- Do retries enforce backoff, limits, and state checks before resending?
- Are locks or idempotency keys used when jobs can run concurrently?
- Are checkpoints and mid-failure resumption paths in place?
- Are post-run outcomes verified and logs sufficient for investigation?
- Are credentials issued via secret managers/workload identities with least privilege?

## Post-Improvement Checklist

- Have routine changes moved back into pull requests and the authoritative config source?
- Does each resource have one identified writer?
- Do new states have clear ownership boundaries, permissions, and dependencies?
- Are post-refactor plans free of unintended changes?
- Can scripts execute safely on the first run, second run, and after mid-run failures?
- Are there tests covering existing resources, missing permissions, and API timeouts?
- Are drift, lock wait times, reruns, and manual interventions tracked?
- Have runbooks and accountable owners been updated?

Persistent manual edits, oversized shared states, and hard-to-rerun scripts indicate that an IaC workflow lacks clear boundaries and verifiability. By bringing manual changes back into code, partitioning state by ownership and blast radius, and designing scripts with explicit inputs, idempotency, and error handling, teams reduce collisions, achieve predictable deployments, and recover more effectively when incidents strike.
