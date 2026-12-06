# Simulating Failed Apply, Stale Lock, and Recovery from Backed-Up State

## Practice Objectives

In this lab, you build a local Terraform environment to simulate three common infrastructure operations incidents:

- A `terraform apply` creates several resources and then fails at a later step.
- Another run cannot acquire the state lock because a process holds it, letting you distinguish an active lock from a lock orphaned after an incident.
- State is lost or must be restored from a backup, after which you verify Terraform continues managing the exact resources.

Afterward, you will be able to read logs, inspect resource addresses in state, verify lock metadata, choose how to handle locks, and restore state safely. The lab uses `terraform_data` and the local backend to avoid creating cloud resources or incurring costs. All commands and actions run inside a dedicated lab directory.

## Context and Safety Principles

Terraform executes operations following the dependency graph. Independent resources may run concurrently; dependent resources wait for upstream steps to finish. When an operation fails, previously completed steps may remain in place and be recorded in state. Terraform does not provide an atomic transaction spanning all provider APIs, so never assume a failed apply automatically rolled back all changes.

State locks protect state from concurrent writes by multiple processes. If a process is still running, a lock error is a signal to wait or coordinate with that process. If a process terminated abnormally and the backend still retains a lock record, verify ownership before removing the lock. `force-unlock` is not a routine cleanup command.

State backups preserve the information Terraform uses to link resource addresses to managed objects. They are not application data backups. In this lab, resources are `terraform_data`, so state can be restored without touching real servers, databases, or volumes. When working with production backends, state can hold sensitive data, and overwriting state incorrectly can cause Terraform to lose track of live infrastructure.

Keep the entire lab inside a fresh directory, never pointing backends to real workspaces or state. Use no cloud credentials in this lab. Never manually delete lock files and never pass `-lock=false` to bypass locks.

## Preparing the Lab Directory

Create a `terraform-recovery-lab` directory and open a terminal inside it. Example PowerShell on Windows:

```powershell
New-Item -ItemType Directory -Force state, state-backups, quarantine | Out-Null
```

On Linux or macOS:

```bash
mkdir -p state state-backups quarantine
```

Create `.gitignore` to avoid committing state, plans, and working data:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
state/
state-backups/
quarantine/
```

State and plan files can contain sensitive information. Backup directories must have restricted access, follow workstation encryption policies, and never be uploaded to public repositories.

## Creating the Simulation Configuration

Create `main.tf` with the following contents. The configuration uses the local backend and `terraform_data` resources built into Terraform 1.4 and later.

```hcl
terraform {
  required_version = ">= 1.4.0"

  backend "local" {
    path = "state/terraform.tfstate"
  }
}

variable "simulate_failure" {
  description = "When true, the check step intentionally exits non-zero to simulate a failed apply"
  type        = bool
  default     = true
}

variable "lock_demo_token" {
  description = "Change token to force re-running the resource demonstrating lock holding"
  type        = string
  default     = "initial"
}

variable "lock_demo_seconds" {
  description = "Duration to hold the apply process during the lock demonstration"
  type        = number
  default     = 0

  validation {
    condition     = var.lock_demo_seconds >= 0 && var.lock_demo_seconds <= 120
    error_message = "lock_demo_seconds must be between 0 and 120."
  }
}

resource "terraform_data" "foundation" {
  input = {
    layer = "foundation"
  }
}

resource "terraform_data" "network" {
  input = {
    layer = "network"
  }

  depends_on = [terraform_data.foundation]
}

resource "terraform_data" "failure_point" {
  input = {
    simulate_failure = var.simulate_failure
  }

  depends_on = [terraform_data.network]

  provisioner "local-exec" {
    command     = var.simulate_failure ? "exit 1" : "Write-Output 'recovery-step-ok'"
    interpreter = ["PowerShell", "-NoProfile", "-Command"]
  }
}

resource "terraform_data" "application" {
  input = {
    layer = "application"
  }

  depends_on = [terraform_data.failure_point]
}

resource "terraform_data" "lock_demo" {
  triggers_replace = var.lock_demo_token

  depends_on = [terraform_data.application]

  provisioner "local-exec" {
    command     = "Start-Sleep -Seconds ${var.lock_demo_seconds}"
    interpreter = ["PowerShell", "-NoProfile", "-Command"]
  }
}
```

The `failure_point` resource has a create-time provisioner that returns a non-zero exit code when `simulate_failure=true`. This is an intentional way to simulate failure in the lab; provisioners are not the default choice for deploying real applications. Because `application` depends on `failure_point`, Terraform cannot create `application` until the check step succeeds. `lock_demo` depends on `application` so the lock demonstration runs only after the main chain completes.

On Linux or macOS, replace the `failure_point` provisioner with:

```hcl
provisioner "local-exec" {
  command     = var.simulate_failure ? "exit 1" : "echo recovery-step-ok"
  interpreter = ["/bin/sh", "-c"]
}
```

And replace the `lock_demo` provisioner with:

```hcl
provisioner "local-exec" {
  command     = "sleep ${var.lock_demo_seconds}"
  interpreter = ["/bin/sh", "-c"]
}
```

Do not mix the two interpreter styles in the same run. Pick the configuration matching your runner's operating system.

Initialize the backend:

```powershell
terraform init
```

Check Terraform version and configuration:

```powershell
terraform version
terraform validate
```

The `local` backend stores state in `state/terraform.tfstate`. This lab needs no cloud provider. If Terraform does not recognize `terraform_data`, verify the CLI version meets the requirement before proceeding.

## Part 1: Simulating a Partially Failed Apply

Keep `simulate_failure=true` as the default. Generate a plan:

```powershell
terraform plan -out=partial-failure.tfplan
terraform show partial-failure.tfplan
```

Observe the dependency graph in the plan: `foundation` precedes `network`, followed by `failure_point`; `application` and `lock_demo` depend on earlier steps. The plan displays the resources scheduled for creation. Do not add `-target`, as the objective is observing natural graph ordering.

Apply the plan:

```powershell
terraform apply partial-failure.tfplan
```

**Expected Outcome**

The `failure_point` provisioner exits non-zero. Terraform reports an apply failure. Previously created resources remain in state; the resource whose create-time provisioner failed is marked tainted so Terraform retries creating it next time. `application` and `lock_demo` are not created because their dependency failed.

Inspect state after the failure:

```powershell
terraform state list
terraform state show terraform_data.foundation
terraform state show terraform_data.network
terraform state show terraform_data.failure_point
terraform show
```

Record your observations:

- Which resource addresses now appear in state?
- Which resource is marked tainted?
- Were `application` and `lock_demo` created?
- Which step did the logs report as failing and what exit code was returned?

Never assume the entire apply rolled back. Cross-check state with run logs. In this lab, `terraform_data` creates no remote infrastructure, so there are no cloud resources to look up in a console.

### Fixing the Root Cause and Re-Running

Set `simulate_failure` to `false`. Create a fresh plan rather than reusing the old one:

```powershell
terraform plan -var="simulate_failure=false" -out=recovery.tfplan
terraform show recovery.tfplan
```

The new plan handles the tainted `failure_point` resource and proceeds to create `application`, followed by `lock_demo`. Inspect all create/update/delete/replace actions before applying.

```powershell
terraform apply recovery.tfplan
```

Verify:

```powershell
terraform state list
terraform plan -var="simulate_failure=false"
```

After a successful apply, all five expected resources appear in state and the next plan shows no unexpected changes. If resources show replacements or further actions, inspect the diff and taint status before continuing.

## Part 2: Observing State Locks While a Process Is Running

The local backend supports state locking. We will make an apply hold the lock for 45 seconds by changing `lock_demo_token`, forcing `terraform_data.lock_demo` to be replaced and its provisioner to run again.

Open two terminals in the same lab directory. In Terminal A, run:

```powershell
terraform apply -var="simulate_failure=false" -var="lock_demo_token=hold-45-a" -var="lock_demo_seconds=45"
```

While the command is running and the provisioner is sleeping, switch to Terminal B and attempt to read state using a lock-requiring command:

```powershell
terraform plan -lock-timeout=0s -var="simulate_failure=false" -var="lock_demo_token=hold-45-a" -var="lock_demo_seconds=45"
```

Terminal B should report failing to acquire the state lock because Terminal A holds it. This is normal lock contention: process A is still active. Never run `force-unlock` in this situation.

Wait for Terminal A to finish, then re-run `plan` in Terminal B. Once no apply process remains, the command acquires the lock and inspects state.

### Distinguishing Active Locks from Orphaned Locks

An active lock is held by a valid running process or run. An orphaned lock is a lock record left behind after a process terminated abnormally without the backend releasing it. Both scenarios present the same initial symptom—other commands fail to acquire the lock—so check metadata and ownership before taking action.

To observe an orphaned lock, you can extend this lab onto a dedicated remote sandbox backend that supports locking, such as S3 native lock files or HCP Terraform. Never use a production backend. Run a long apply in the sandbox, confirm the lock exists, and only in that test environment simulate an abnormally terminated runner per platform operational guidance. Then:

1. Check active runs/jobs and confirm no apply process is still running.
2. Read the lock metadata: lock ID, operation, holder, creation time, state path, and host/version details if provided by the backend.
3. Cross-check runner logs and pipeline history to confirm the lock belongs to the terminated run.
4. Only after confirming the lock is genuinely orphaned, unlock using the exact lock ID:

```powershell
terraform force-unlock LOCK_ID
```

Replace `LOCK_ID` with the ID read from the error message or backend metadata. The command may prompt for confirmation. Never guess IDs, never delete lock objects/files directly, and never pass `-force` without understanding the consequences. After unlocking, run `plan` to inspect state and resources before applying further.

The local backend may rely on OS-level locks that release automatically when a process ends, even if killed abruptly. If no lock remains after terminating the process, record that as the backend's behavior and stop the stale-lock simulation there. Do not fabricate fake locks or delete lock files to force an error. The goal is learning how to verify live state, not forcing every backend to behave identically.

### When Must You Never Run `force-unlock`?

- When the lock-holding process is still running or run status is unclear.
- When another pipeline is applying against the same state.
- When you have not verified the backend, workspace, state path, or lock ID.
- When you have seen only a lock error without checking owner and timestamp.
- When attempting to use `force-unlock` to bypass permission, network, or backend errors.

If uncertain, wait for the run owner to confirm or escalate per team procedure. `-lock=false` disables concurrency protection and risks overwriting state; never use it as a fix for lock errors.

## Part 3: Backing Up State Once Stable

After a successful apply with `simulate_failure=false`, list resources and take a state copy. With the local backend, the state file sits at `state/terraform.tfstate`:

```powershell
terraform state list
Copy-Item -LiteralPath state/terraform.tfstate -Destination state-backups/checkpoint.tfstate
Get-Item state-backups/checkpoint.tfstate
```

Record the timestamp, commit/configuration, workspace, and Terraform version alongside the backup. Never edit backup contents manually. Protect the file because state can contain sensitive data.

For remote backends, do not assume a local state file exists to copy. Use the backend's versioning/snapshot mechanisms or export state via:

```bash
terraform state pull > state-backups/checkpoint.tfstate
```

Store the file in an encrypted, access-controlled location. Never commit state files to Git. In PowerShell, write output as UTF-8 without BOM per organizational standards; avoid default redirection commands that encode JSON as UTF-16.

## Part 4: Simulating State Loss and Restoring from Backup

Perform this part only on the local backend inside the lab directory. Before starting, confirm no Terraform processes are running and no terminal holds a lock.

Verify the current state file and backup:

```powershell
Get-Item state/terraform.tfstate
Get-Item state-backups/checkpoint.tfstate
```

Simulate losing the state file by moving it into the quarantine directory rather than deleting it:

```powershell
Move-Item -LiteralPath state/terraform.tfstate -Destination quarantine/terraform.tfstate.before-restore
```

Restore the saved snapshot:

```powershell
Copy-Item -LiteralPath state-backups/checkpoint.tfstate -Destination state/terraform.tfstate
```

Re-read state and generate a plan:

```powershell
terraform state list
terraform plan -var="simulate_failure=false" -var="lock_demo_token=hold-45-a" -var="lock_demo_seconds=45"
```

In this lab, the plan is expected to show zero changes because the backup was taken after a successful apply and `terraform_data` has no external resources. If a plan proposes recreating or deleting resources, stop and compare the backup with pre-restore state. Never apply an unexplained plan.

Keep `quarantine/terraform.tfstate.before-restore` until verification finishes. After finishing the lab, clean up the lab directory per workstation policy; never apply such cleanup steps to real state or backups.

### Remote State Restoration Requires Extra Controls

When state resides in a remote backend, recovery requires:

1. Stopping pipelines and confirming no apply is running.
2. Verifying backend, workspace, state key, lineage, and serial.
3. Saving the current state copy for comparison before making changes.
4. Selecting the exact backup version from backend history and verifying its timestamp.
5. Comparing resource addresses/IDs in the backup against live infrastructure.
6. Using a restoration workflow supported by the backend and organization; never blindly overwrite an actively updated state.
7. Running `plan` and reviewing every action post-recovery.

If using `terraform state push`, Terraform checks lineage and serial to prevent overwriting newer state. Never use `-force` to bypass these checks just to make the command succeed. An older backup may lack resources created after the backup timestamp; restoring it without reconciliation causes Terraform to lose bindings and propose creating duplicate resources.

## Part 5: Reading Results and Completing the Runbook

Fill in your observations in the table below within your lab notes:

| Checkpoint | Evidence to Record |
|---|---|
| Partially failed apply | Created resource addresses, tainted resource, dependency-blocked resources, and primary error line |
| Recovery apply | Modified variable, actions in the recovery plan, and post-apply state |
| Lock contention | Command in Terminal B, displayed lock ID/metadata, and lock-holding process |
| Stale lock (if reproducible by backend) | Evidence the process terminated, lock metadata, stale determination rationale, and unlock action |
| State backup | Creation timestamp, location, file size, and access permissions |
| State restore | Before/after resource addresses, plan outcome, and any diffs needing explanation |

Answer these questions:

1. Why can resources created before an error still exist after a failed apply?
2. Why is `terraform state list` insufficient to prove remote resources still exist and are healthy?
3. What evidence proves a lock is active? What evidence is needed before concluding a lock is orphaned?
4. Why must `force-unlock` never be used while another apply is still running?
5. What information does a state backup restore? What data does it not restore?
6. If a backup has an older serial than current state, what must you check before restoring?
7. If a post-restore plan proposes recreating a production resource, what must you do before applying?

## Extension: Applying to a Remote Backend

After completing the local lab, repeat the lock and backup portions in an isolated sandbox account. Example S3 backend supporting native lock files:

```hcl
terraform {
  backend "s3" {
    bucket       = "REPLACE_WITH_SANDBOX_STATE_BUCKET"
    key          = "recovery-lab/terraform.tfstate"
    region       = "REPLACE_WITH_APPROVED_REGION"
    use_lockfile = true
  }
}
```

Bucket, key, and region must be approved sandbox values. Use short-lived credentials with least-privilege permissions for the state object and lock file. Enable versioning, encryption, and auditing per organizational policy. Never test against a bucket holding production state.

Run a long apply in Terminal A and attempt another plan in Terminal B to observe lock contention. If simulating an abnormally terminated process, do so strictly in the sandbox after understanding how the backend handles locks and how to check active runs. Once verified orphaned, run `terraform force-unlock` with the exact ID. Never delete `.tflock` directly in the bucket.

When switching from the local backend to a remote backend, Terraform may ask to migrate state. Read the prompt carefully, verify the target is the sandbox key, and back up local state before accepting migration. Never change the backend in a directory holding real state just to run this extension.

## Completion Criteria

- [ ] Initialized the lab with the local backend and no cloud credentials.
- [ ] Intentionally triggered a partially failed apply and inspected state after failure.
- [ ] Identified the tainted resource and resources uncreated due to dependencies.
- [ ] Fixed inputs, generated a fresh recovery plan, and applied successfully.
- [ ] Observed lock contention across two terminals without unlocking an active lock.
- [ ] Clearly distinguished stale locks from active locks held by legitimate processes; recorded if the local backend auto-released on exit.
- [ ] Created a state backup once the lab system stabilized.
- [ ] Simulated state loss by quarantining the file and restored from backup.
- [ ] Ran `plan` after restore and explained all proposed actions.
- [ ] Documented evidence, areas for improvement, and simulation limitations.

## Conclusion

A failed apply can leave behind successfully created resources and an intermediate state. Operators must read logs, inspect state, and understand the dependency graph before re-running. State locking protects concurrent writes; unlock only after confirming the lock-holding process terminated and an orphaned lock genuinely remains in the backend. State backups restore Terraform's management bindings, whereas application data requires its own backup and restore procedures.

This lab establishes a repeatable drill: intentionally induce failure in an isolated environment, fix the root cause, observe locking, back up state, restore a copy, and verify the plan. When applying these steps to real environments, incorporate live resource verification, secret protection, change approvals, and service-specific backup/restore workflows.
