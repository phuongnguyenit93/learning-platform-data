# Maintaining Runbooks, Ownership, and Handoff Procedures

Terraform lets teams describe infrastructure as reviewable, repeatable configuration, yet a repository operates well only when everyone knows who owns each part, how to make changes, and where to find instructions during an incident. Runbooks, ownership, and handoff procedures form that operational layer: runbooks document agreed procedures, ownership establishes accountability, and handoffs transfer sufficient context for recipients to continue work safely.

In a Terraform system, responsibilities may be divided across root modules, shared modules, states, providers, pipelines, or deployed services. Multiple people on a team may contribute code, yet every operational scope needs a clear owner, a backup, and an escalation path. This lesson shows how to design those elements and apply them across the infrastructure change lifecycle.

## 1. What Is a Runbook and Why Maintain It?

A runbook is an operational guide for executing a specific task. A good runbook tells the operator the starting conditions, required permissions, commands to run, expected results, verification steps, and how to handle failures.

In a Terraform project, runbooks may document:

- How to initialize a root module and select the right backend/workspace.
- How to generate a plan, store artifacts, review, and apply.
- How to handle a stuck state lock or stale saved plan.
- How to detect drift and decide whether to accept out-of-band changes.
- How to import existing resources or move resource addresses.
- How to restore state from backups.
- How to roll back an application change or recover infrastructure when an apply fails.
- How to hand off a change awaiting review or an unresolved incident.

A runbook differs from architecture documentation. Architecture docs explain how the system is designed; runbooks instruct operators on performing a concrete action under defined conditions.

### 1.1. Characteristics of a Usable Runbook

A runbook should include:

1. **Purpose:** the problem or operation the runbook addresses.
2. **Scope:** affected root modules, environments, services, or states.
3. **Owner:** the team or role responsible for keeping the content current.
4. **Prerequisites:** permissions, tools, versions, backends, and required inputs.
5. **Execution steps:** ordered commands and actions.
6. **Expected output:** outputs or states to observe.
7. **Post-operation checks:** how to confirm success.
8. **Error handling:** stop conditions, investigation steps, and escalation paths.
9. **Recovery:** backups, rollback options, or blast-radius containment.
10. **Review history:** last verified date and confirming reviewer.

A runbook should never merely list commands. For example, listing an apply command without explaining how to verify the workspace, review the plan, and confirm approval makes it easy for operators to apply to the wrong environment.

## 2. Defining Ownership Scope in Terraform

Ownership is the responsibility for maintaining the quality and operation of a scope. The owner does not have to write every line of HCL; the owner ensures reviews happen, runbooks stay current, and someone can take over when needed.

Ownership can be divided across layers:

| Scope | Primary responsibilities | Examples |
|---|---|---|
| Root module | Deployment lifecycle of an environment or system | network-dev, application-prod |
| Shared module | Interfaces, compatibility, and shared module changes | modules/network, modules/iam |
| State/backend | Access control, backups, locking, and state recovery | S3 bucket storing Terraform state |
| Provider/platform | Provider versions, credentials, accounts, and regions | AWS provider and production accounts |
| CI/CD | Plan/apply pipelines, artifacts, and approvals | Production deployment workflow |
| Service | SLOs, configuration, and readiness of services running on infrastructure | API, database, message broker |

Scopes must be distinct enough so two teams do not assume the other is responsible. If a shared module is used by multiple teams, designate a single owning team and define how other teams propose changes.

### 2.1. Distinguishing Author, Reviewer, and Owner

Three roles can be held by different people:

- **Author:** prepares the change, describes the rationale, scope, and expected results.
- **Reviewer:** checks design, plan, impact, and compliance with conventions.
- **Owner:** holds ultimate accountability for the scope, decides direction, and ensures ongoing maintenance.

One person may wear multiple hats for minor changes, yet production or critical state changes should receive independent review per team policy. The person executing apply must also hold appropriate permissions and follow approvals.

### 2.2. Every Scope Needs a Primary Owner and a Backup

If only one person knows how to operate a root module, the team has a single point of failure. Define:

- A primary owner responsible for updates and technical decisions.
- A backup owner able to review or take over when the primary owner is unavailable.
- An escalation group when incidents exceed the owner's authority or scope.
- A channel or system recording changes and decisions so other team members can access them.

Do not let ownership information live only in direct messages or one person's memory. Store it in the repository or a managed team documentation system.

## 3. Recording Ownership in the Repository

Ownership should sit close to the code it governs. When a repository contains multiple modules or root modules, combine CODEOWNERS, directory-level READMEs, and shared runbooks.

Example CODEOWNERS file:

~~~text
# Shared Terraform modules
/modules/network/       @platform-network
/modules/iam/           @platform-security

# Environment root modules
/environments/dev/      @platform-dev
/environments/prod/     @platform-operations @platform-security

# CI/CD and operational documentation
/.github/workflows/     @platform-operations
/docs/runbooks/         @platform-operations
~~~

This is an illustrative example following the conventions of your Git platform. CODEOWNERS can automatically request owner reviews when files in the corresponding path change, yet the file itself does not grant cloud permissions, replace approval policies, or guarantee designated reviewers are available.

### 3.1. README for Each Root Module

Each root module should have a README explaining its purpose and how to operate it. Example:

~~~markdown
# Production network

## Scope
Manages shared VPCs, subnets, route tables, and security groups for production.

## Owners
- Primary: Platform Network
- Backup: Platform Operations
- Escalation: Infrastructure Lead

## State
- Backend: S3 remote backend
- Workspace: default
- State key: network/production/terraform.tfstate

## Deploy
1. Verify the AWS account and region.
2. Initialize Terraform using the lock file.
3. Generate a saved plan and review it.
4. Apply the exact approved artifact.

## Runbooks
- docs/runbooks/terraform-plan-apply.md
- docs/runbooks/state-recovery.md
- docs/runbooks/drift-response.md
~~~

Never place access keys, secrets, passwords, or state contents in a README. Record only backend identifiers and documentation paths; actual access is granted through separate authentication mechanisms.

### 3.2. Do Not Let Ownership Metadata Go Stale

Ownership should be reviewed whenever:

- Teams reorganize or rename.
- A service transfers to another team.
- A root module is split or merged.
- A shared module gains new consuming teams.
- A primary or backup owner leaves the project.
- A backend or pipeline migrates to another platform.

An outdated team name in CODEOWNERS or a README can stall reviews. Treat ownership changes as operational changes requiring confirmation.

## 4. Responsibility Matrix for Terraform Changes

A RACI matrix helps teams see who executes, who is ultimately accountable, who is consulted, and who is informed.

- **R — Responsible:** directly performs the work.
- **A — Accountable:** holds ultimate accountability and makes the final decision.
- **C — Consulted:** provides input or subject-matter expertise.
- **I — Informed:** kept updated on progress or outcomes.

Example matrix for a production change:

| Activity | Author | Module owner | Operations | Security | Service owner |
|---|---|---|---|---|---|
| Describe requirement | R | C | C | C | A |
| Design HCL | R | A | C | C | C |
| Review shared module | C | A/R | C | C | I |
| Review production plan | R | C | A | C | C |
| Assess IAM/network risk | C | C | C | A/R | I |
| Apply per approval | I | C | A/R | C | I |
| Verify service post-deploy | C | I | R | I | A |
| Update runbook | R | A | C | C | I |

RACI is a reference template only. Each organization must tailor it to actual authority. Each activity should have one clear Accountable role to avoid fragmented decision-making.

### 4.1. Separating Permissions by Environment

Permissions in dev and production typically differ. A possible design:

- Developers have permission to create branches, edit HCL, and run plans in development environments.
- Module owners review changes affecting shared module interfaces or behavior.
- Operations or authorized delegates apply production.
- Security reviews changes to IAM, network boundaries, encryption, or secret access.
- Service owners confirm readiness and application impact.

Do not grant state write permissions or cloud modification permissions to everyone simply because they have read access to the repository. Backend IAM/RBAC and pipeline credentials must reflect ownership policies.

## 5. Runbook for the Terraform Change Workflow

A Terraform change should follow a traceable workflow from request to deployment outcome.

~~~mermaid
flowchart TD
    A["Change request"] --> B["Author identifies scope and owners"]
    B --> C["Edit HCL and documentation"]
    C --> D["Generate plan"]
    D --> E["Review code and plan"]
    E --> F{"Approved?"}
    F -->|"No"| C
    F -->|"Yes"| G["Apply exact approved plan"]
    G --> H["Verify infrastructure and service"]
    H --> I["Update runbook and record outcome"]
    I --> J["Handoff / close change"]
~~~

### 5.1. Request Intake

A change request should specify:

- Problem or goal to solve.
- Affected root modules and environments.
- Resources or modules expected to change.
- Impact level and desired deployment window.
- Requester, service owner, and module owner.
- Success criteria and post-deployment verification steps.

Requests missing scope or success criteria should be clarified before editing HCL. This helps reviewers judge whether the plan solves the actual need.

### 5.2. Author Prepares the Change

The author should:

1. Verify the branch and base commit.
2. Read the root module's README/runbook.
3. Check provider versions and the lock file.
4. Edit HCL within the assigned scope.
5. Update examples or runbooks if operational steps change.
6. Run appropriate configuration checks in permitted environments.
7. Describe resources to be created, modified, replaced, or destroyed.

Changes to shared modules require evaluating calling modules. Do not review only the edited module if the module interface affects multiple teams.

### 5.3. Generating and Reviewing the Plan

In workflows using saved plans, the pipeline creates a plan from the exact commit and inputs:

~~~bash
terraform init -lockfile=readonly
terraform plan -out=tfplan
terraform show -no-color tfplan
~~~

Reviewers must verify:

- Correct root module, backend, workspace, account, and region.
- The plan was generated from the commit under review.
- Providers were installed according to the lock file.
- Which resources will be created, updated, replaced, or destroyed.
- Whether IAM, networking, encryption, or data are affected.
- Whether there are values known after apply or deferred data sources.
- That artifacts are protected because plans can contain sensitive data.

Approvals must be bound to a specific plan artifact. If state, commit, inputs, or environment change after review, generate a new plan and review again.

### 5.4. Apply and Verification

An authorized operator or pipeline applies the exact approved saved plan:

~~~bash
terraform apply tfplan
~~~

After apply, verify:

- The command completed and state was written successfully.
- Resources are in the expected state.
- Non-sensitive outputs hold expected values.
- Service health checks or smoke tests pass.
- Logs and alerts show no new errors.
- Runbooks or change records are updated.

Do not treat a successful apply exit code as sole proof that a service is ready. A VM created successfully may still fail to start the application or reach its dependencies.

## 6. Incident and Escalation Runbooks

Incident runbooks must help on-call engineers assess blast radius, preserve state, and engage authorized responders.

### 6.1. Unreleased State Lock

When Terraform reports failure to acquire a state lock:

1. Do not disable locking to continue.
2. Check whether a pipeline or operator is actively running plan/apply.
3. Identify the lock ID, timestamp, and active operation from backend information.
4. Contact the owner of the lock-holding operation.
5. Wait for legitimate operations to finish.
6. Use `force-unlock` only after verifying the lock is orphaned and you are authorized under the runbook.
7. Record the root cause and resolution outcome.

Do not delete lock files or manually edit state to clear a lock without following the backend's documented procedure.

### 6.2. Stale Saved Plan

If apply reports the saved plan is stale:

1. Stop retrying the old plan file.
2. Identify which run updated state.
3. Verify the backend, workspace, and cloud identity.
4. Generate a new plan from current state.
5. Re-review the changes and obtain fresh approval.
6. Apply the exact new artifact.

If out-of-band changes occurred, assess drift before generating a new plan.

### 6.3. Out-of-Band Drift

When drift is detected:

- Identify who or what system modified the resource.
- Check whether the change was approved.
- Assess security and availability impact.
- Use refresh-only to observe live state where appropriate.
- Decide whether to update configuration to accept the change or restore infrastructure to the desired state.
- Record the decision and responsible owner.

Do not use `ignore_changes` to hide drift without clearly identifying the owner of the ignored attribute.

### 6.4. Partial Apply Failure

An apply may create or update several resources before failing on a later step. In that case:

1. Do not assume infrastructure is unchanged.
2. Read the error and identify completed resources.
3. Inspect state and live infrastructure status.
4. Preserve necessary log evidence while stripping secrets.
5. Engage the owner of the affected root module or provider.
6. Generate a new plan from current state.
7. Review remaining changes before re-applying.

Do not restore state from a backup merely to make an error disappear. Restoring state to the wrong point in time can cause Terraform to lose track of existing resources.

### 6.5. When to Escalate?

Escalate to the owner or incident lead when:

- There is risk of data loss or production outage.
- State is corrupted, missing, or inaccessible.
- It is unclear who holds authority over a resource.
- IAM or network changes break access.
- A critical resource is unexpectedly replaced or destroyed.
- There are signs of exposed credentials or state.
- No owner is available or required permissions are lacking.

The on-call responder must clearly document what was checked, actions taken, current results, and next decisions needed from others.

## 7. Handoff Procedures

A handoff transfers responsibility and context from the current handler to a recipient. Perform a handoff during shift changes, owner absences, multi-day changes, or incident transfers between teams.

A good handoff answers:

- What is happening?
- Why does it need to be done?
- Which scopes and environments are affected?
- What is the current status?
- What has been completed and what remains?
- What are the risks or stop conditions?
- Who holds decision or approval authority?
- What are the next steps and who owns them?

### 7.1. Handoff Template for Terraform Changes

~~~markdown
# Handoff: <change-or-incident>

## Context
- Root module:
- Environment:
- Backend/workspace:
- Repository and commit:
- Related change request:

## Ownership
- Current owner:
- Receiving owner:
- Reviewer/approver:
- Escalation contact:

## Current status
- Completed:
- In progress:
- Blocked by:

## Plan and state
- Plan artifact ID:
- Plan created at:
- State last observed:
- Last successful operation:
- Lock status:

## Risk and stop conditions
- Potential impact:
- Known drift:
- Sensitive data/artifacts:
- Stop if:

## Next actions
1. Action:
   - Owner:
   - Expected result:
2. Action:
   - Owner:
   - Expected result:

## Evidence
- Review/approval:
- Logs or links:
- Verification result:
~~~

Never put passwords, tokens, access keys, or state contents into a handoff. Use links to access-controlled artifact/log stores and grant access only to those who need it.

### 7.2. Handing Off a Plan Awaiting Apply

When a plan has been reviewed but not yet applied, the sender must specify:

- The exact saved plan artifact and the commit that produced it.
- Backend, workspace, account, and region.
- Provider lock file and input set used.
- Which artifact existing approvals are bound to.
- Whether state has changed since the plan was created.
- Whether the plan is still within validity windows per team policy.
- What the recipient must verify before applying.

If state and context cannot be confirmed as still valid, generate a new plan and re-review. Never hand off a bare “plan is ready” message without the artifact and environment context.

### 7.3. Handing Off an Open Incident

When an incident remains unresolved, hand off both system state and decision state:

- Symptoms and start time.
- Affected services, accounts, regions, and resources.
- User-facing impact severity.
- Hypotheses tested and results.
- Actions already taken, including failed attempts.
- State/lock status and last apply run.
- Next actions, who is authorized to run them, and stop conditions.
- Communication channels and next update time.

The sender must confirm the recipient has accepted responsibility. Sending a document without acknowledgment does not constitute transferred ownership.

## 8. Updating Runbooks After Changes

Runbooks easily go stale if written only once. Update documentation in the same pull request whenever a change affects operational procedures.

Review runbooks for updates when:

- Backend, workspace, or state location changes.
- Plan/apply pipelines or approval rules change.
- Providers or modules introduce breaking changes.
- Import, migration, or state recovery procedures change.
- An incident reveals missing or inaccurate instructions.
- Ownership or escalation contacts change.
- A manual task is automated or retired.

### 8.1. Reviewing Runbooks Like Code

Runbooks need reviewers who understand real-world execution. Reviewers should verify:

- Commands match current Terraform/provider versions.
- Commands run inside the right root module.
- Prerequisites and permissions are fully stated.
- Expected outputs are observable.
- Error handling instructions are safe.
- No commands risk destroying state or infrastructure unintentionally.
- No secrets are accidentally written into logs or documentation.
- Links and owners remain active.

For high-risk actions such as state restores or force-unlocks, runbooks should require independent confirmation or approval per policy.

### 8.2. Scheduling Periodic Reviews

Set review cadences based on risk level:

| Document/scope | Reference review cadence | Reviewer |
|---|---|---|
| Production and state recovery runbooks | Quarterly or post-incident | Operations owner |
| Shared modules | On version/interface changes and periodically | Module owner |
| Ownership/CODEOWNERS | On team changes and quarterly | Team lead |
| CI/CD procedures | On pipeline changes and periodically | CI/CD owner |
| Non-production environment runbooks | On major changes or team cadence | Environment owner |

These are reference cadences. Organizations should choose frequencies based on change velocity, criticality, and audit requirements.

## 9. Managing Shared Modules Across Multiple Teams

Shared modules bring reuse benefits while widening the blast radius of changes. Module owners must maintain stable interfaces, input/output documentation, and a release process.

A shared module should have:

- A README describing purpose, inputs, outputs, and examples.
- Clear versioning if distributed across multiple root modules.
- A CHANGELOG recording changes and breaking changes.
- CODEOWNERS designating the reviewing team.
- A deprecation and migration workflow.
- Example configurations validated in CI.
- Guidance for rolling back or pinning prior versions when appropriate.

### 9.1. Changing Module Interfaces

When adding, renaming, or removing inputs/outputs, owners must evaluate calling modules. For breaking changes:

1. Identify consumers and affected root modules.
2. Announce the change and timeline.
3. Provide a migration guide.
4. Release the new version per policy.
5. Give consuming teams time to upgrade.
6. Track migration progress before retiring old versions.

Do not change a shared module without notifying consuming teams. A small input change can alter plans across many environments.

### 9.2. State and Resource Ownership

Every state needs a clear ownership scope. Avoid letting two root modules manage the same resource or multiple teams write to the same state location without a unified workflow.

The state owner is responsible for:

- Backend read/write permissions.
- Locking and handling lock failures.
- Backups/versioning and recovery.
- State migrations.
- Pipeline access control.
- Coordinating concurrent changes.

The resource/module owner may differ from the backend owner, yet both must coordinate clearly when changes affect state.

## 10. Operational Records and Traceability

Teams should maintain records for significant changes, especially in production. A record does not need to duplicate the entire plan or state; it should show who changed what, why, who reviewed it, and what happened.

Minimum information:

- Change request or pull request.
- Commit SHA.
- Root module and environment.
- Backend/workspace.
- Plan artifact ID or identifier.
- Reviewers and approvers.
- Apply executor and timestamp.
- Post-deployment verification result.
- Whether runbooks were updated.
- Open incidents or follow-ups.

Never write secrets into audit records. If plans or logs must be retained for investigations, use an access-controlled artifact store with appropriate retention limits.

### 10.1. Tracking Open Action Items

A handoff is complete only when follow-up actions have owners and completion criteria. Avoid vague entries like “check later” or “team to follow up.”

Example:

| Action | Owner | Completion criteria |
|---|---|---|
| Generate new plan from merged commit | Platform Network | Artifact bound to right commit and workspace |
| Review route table changes | Network Owner | Approval and comments recorded |
| Production apply | Operations | Approved saved plan applied |
| Verify endpoint | Service Owner | Smoke test passes with no new alerts |
| Update runbook | Module Owner | Documentation PR merged |

## 11. On-Call Shift Coordination Principles

In environments with rotating operators, standardize update cadences:

- Record status immediately after any operation affecting state or infrastructure.
- Announce when starting plan/apply to avoid overlapping operations.
- Never share credentials through handoff channels.
- Log the lock ID and active operation when encountering lock failures.
- Transfer ownership explicitly during shift changes.
- Never proceed with an unreviewed or unapproved plan on your own.
- Confirm the recipient has taken over before the sender ends their shift.
- Update runbooks if instructions prove outdated.

When multiple responders work an incident, the incident lead must coordinate operations that could impact state. Designate one person to sequence actions so multiple responders do not apply or alter resources concurrently.

## 12. Common Pitfalls in Maintaining Ownership and Runbooks

### No Clear Owner

When no one knows who decides or reviews, changes stall and incidents are handled inconsistently. Assign primary, backup, and escalation owners for each root module or state scope.

### Assigning a Single Individual to the Whole System

One person can take leave or leave the team. Maintain backup owners and share knowledge through runbooks, reviews, and handoff practice.

### CODEOWNERS Out of Sync with Repository Structure

Outdated ownership rules can miss new directories or ping defunct teams. Review CODEOWNERS alongside structural changes and confirm designated groups remain active.

### Runbooks Containing Commands Without Conditions

An apply command lacking workspace, backend, identity, and approval checks invites deploying to the wrong environment. Add prerequisites, expected outputs, and stop conditions.

### Handoffs Omitting State and Plan Context

Recipients may reuse stale plans or target the wrong workspace. Handoffs must record artifacts, commits, state context, and verification prerequisites before resuming.

### Sending a Handoff Without Recipient Confirmation

Without acknowledgment, accountability can fall through the cracks. Sender and recipient must confirm the moment ownership transfers.

### Neglecting Documentation Updates After Incidents

If runbooks fail to capture new lessons, the team risks repeating the same mistake. Every significant incident should produce a follow-up updating instructions or confirming existing runbooks remain accurate.

### Using Documentation to Store Secrets

Runbooks and READMEs typically have broad read access. Document only how to fetch secrets and where they are managed; never record secret values or state dumps.

## 13. Checklist for Maintaining Runbooks and Ownership

Use this checklist when reviewing a root module:

- [ ] Root module has a README describing scope and environments.
- [ ] Primary owner, backup owner, and escalation contact are defined.
- [ ] CODEOWNERS covers the right directories with active review groups.
- [ ] Backend, workspace, and state location are documented without exposing credentials.
- [ ] Plan/review/apply runbooks exist.
- [ ] Runbooks exist for state locks and stale saved plans.
- [ ] Appropriate drift, import, and state recovery workflows exist.
- [ ] Production apply permissions are separated and documented.
- [ ] Plan artifacts are linked to commits and approvals.
- [ ] Handoffs capture status, risks, receiving owner, and next actions.
- [ ] Runbooks are reviewed after major changes or incidents.
- [ ] Open action items have owners and completion criteria.

## 14. Key Takeaways

Runbooks document how operational tasks are performed; ownership defines who maintains, reviews, and decides; handoffs transfer context and accountability to the incoming owner. In Terraform, clarify ownership across root modules, shared modules, state/backends, providers, and pipelines.

A sound collaboration workflow binds changes to commits, plan artifacts, environments, reviewers, and apply outcomes. Runbooks need prerequisites, execution steps, verification, error handling, and recovery. When handing off, state current status, completed work, risks, artifacts, state context, receiving owner, and next actions.

Maintaining ownership and runbooks as part of source changes reduces reliance on individual memory, keeps incident response orderly, and enables safe ongoing infrastructure management as personnel change.
