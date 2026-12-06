# Operational Documentation, Recovery Guides, and Handover

Infrastructure as Code (IaC) operates sustainably only when responsible personnel can understand the system, execute changes safely, and recover when incidents occur. Source code describes desired infrastructure state, yet does not fully explain who owns resources, which pipelines are authorized to deploy, where state resides, how to handle drift, or what to do when an apply fails mid-flight.

Operational documentation, runbooks, recovery guides, and handover procedures provide the context required for multiple teams to operate IaC together. They must describe executable operations, preconditions, required permissions, expected outcomes, verification methods, and escalation paths. Strong documentation enables an on-call operator to resolve situations without guessing from source code or asking the original author.

In module `DEVOPS_IAC_FUNDAMENTALS`, documentation governance connects code organization, state, dependencies, security, change workflows, CI/CD, and incident recovery. This article covers organizing documentation across the lifecycle, writing practical runbooks, documenting recovery procedures, and handing over responsibilities across teams.

## 1. Distinguishing Types of Operational Documentation

Different documents serve different purposes and should link to one another rather than duplicating content.

| Document Type | Purpose | Typical Audience | Key Contents |
|---|---|---|---|
| Architecture and design | Explain how the system is structured and why | Architects, platform owners, reviewers | Components, dependencies, boundaries, design decisions, and trade-offs |
| Operator/user guide | Guide routine daily operations | Developers, operators, service owners | How to run plans, view status, request changes, and read outputs |
| Runbook | Guide handling of a specific task or scenario | On-call, platform/SRE, service teams | Triggers, preconditions, execution steps, verification, and rollback/escalation |
| Recovery guide | Restore state, infrastructure, or services after incidents | Incident commanders, platform owners, data/service owners | Recovery points, backups, restoration order, data and service checks |
| Handover document | Transfer responsibility between teams or individuals | Handing-over and receiving teams | Scope, owners, permissions, statuses, known issues, schedules, and acceptance criteria |
| Decision record | Preserve decisions and rationale | Maintainers, architects, future reviewers | Context, options, decision, consequences, and review date |

A runbook can link to a recovery guide or detailed architecture doc. Avoid copying entire design documents into every runbook; link to the authoritative source and excerpt only what the operator needs at the moment of execution.

## 2. Principles for Writing Actionable Documentation

Documentation should be written for someone who needs to perform a task in a specific context, even if that person is not the author.

Key principles:

- **Clear scope:** specify the repository, module/root configuration, environment, state/backend, and related resources.
- **Assigned owner:** identify the team accountable for content and the person/team approving critical changes.
- **Explicit preconditions:** state required access permissions, credentials, approvals, backups, and system states before starting.
- **Verification steps:** every critical operation must define expected outcomes and how to confirm them.
- **Stop conditions:** clearly state when to halt, stop proceeding, and escalate.
- **Secret-safe:** never write tokens, passwords, private keys, or sensitive state directly in docs.
- **Versioned history:** store changes via version control with update dates and change reasons.
- **Discoverable:** use consistent titles, keywords, paths, and links.
- **Rehearsed:** recovery runbooks must be tested in suitable environments, not written and forgotten.

A document containing only copy-paste commands without clarifying environment, impact, and stop conditions can lead an operator to run the wrong command in production. For commands capable of modifying or deleting resources, describe scope and review steps clearly before execution.

## 3. Organizing Documentation Structure

Organizations can store documentation inside the IaC repository, an operations docs repo, or a knowledge management system. Wherever stored, documentation must link reliably to code versions and owners.

Example logical layout:

```text
infrastructure/
  environments/
    production/
  modules/
    network/
    compute/
  docs/
    architecture/
    operations/
      deployment-runbook.md
      drift-response.md
      state-recovery.md
      access-and-secrets.md
    handover/
      service-ownership.md
      operations-acceptance.md
    decisions/
      0001-state-boundary.md
```

This is an example structure, not a mandatory layout. Repositories may separate documentation from code if access permissions or publishing workflows require it. In that case, link to the exact module/release version so new documentation does not describe an outdated configuration.

### Documentation Tied to Management Scope

Each critical root module or service should have a landing page describing:

- service name and purpose;
- technical owner and business owner;
- repository, root module directory, and dependent modules;
- managed environments;
- backend, state key/workspace, and access rules;
- plan/apply pipelines and approval gates;
- critical dependencies and consumers;
- dashboards, logs, alerts, and contacts/escalation;
- deployment, drift, incident, and recovery runbooks.

Do not record credential values, sensitive backend key secrets, or state contents on the landing page. Record only reference locations and how to request appropriate permissions.

## 4. Minimum Contents of a Runbook

A runbook needs a consistent structure so on-call operators can locate essential information quickly.

| Section | Questions to Answer |
|---|---|
| Title and objective | What does the runbook handle? |
| Scope | Which services, environments, states, and versions does it apply to? |
| Trigger | When should the runbook run? Which alerts, requests, or change tickets initiate it? |
| Severity/impact | Who, which data, or which services are affected? |
| Owners and roles | Who executes, who approves, and who must be notified? |
| Preconditions | What permissions, backups, approvals, freezes, or info are needed before starting? |
| Procedure | Ordered steps, including exact commands and paths needed |
| Expected result | What does each step look like when successful? |
| Verification | Which state, cloud resources, service health, and logs must be checked? |
| Stop condition | Which signals require halting and escalating? |
| Recovery/rollback | What to do if an intermediate step fails? |
| Evidence | Which run IDs, plans, change IDs, and results must be saved? |
| Revision | Owner, update date, version, and review schedule |

### Writing Clear Procedural Steps

A good step has a specific verb, clear target, and expected outcome. For example:

> In the `environments/production/payments` root module, confirm the workspace and backend key per the service landing page. Run `terraform plan` using the assigned plan identity. Save the plan artifact to the protected store and inspect create/update/replace/destroy actions before requesting approval.

Avoid vague instructions like "check Terraform," "fix state if needed," or "re-run the pipeline." Operators need to know which command, where to run it, with what permissions, and under what conditions to stop.

## 5. Runbook for Routine IaC Changes

Deployment runbooks should guide a team through taking a change from pull request to post-apply verification.

### Before Planning

1. Confirm repository, commit SHA, and root module match the request.
2. Confirm environment, account/project, region, workspace, and backend key.
3. Verify the dependency lock file and Terraform CLI/provider versions.
4. Confirm environment variables come from approved sources.
5. Check pipeline concurrency and ensure no conflicting apply runs are active.
6. Confirm requester, reviewers, and approvers per risk level.

### Plan Review

- Read the summary and per-resource details.
- Check for destroy, replace, and permission/network/data retention changes.
- Confirm the plan ties to the right commit, state, and environment.
- Inspect policy results, tests, and time-bounded exceptions.
- If the plan artifact changed or state updated, generate and re-review a new plan.

### Apply and Verification

1. Only protected jobs receive the apply identity.
2. Apply the exact saved plan approved by the workflow.
3. Check exit code, cloud operations, and Terraform state.
4. Run health checks for the service and dependencies.
5. Check for drift or unintended changes.
6. Record run ID, approver, artifacts, and results.
7. Notify owners and close the change record once completion criteria are met.

If an apply fails mid-way, do not immediately rerun. Inspect actual resources and state before deciding to retry, import, refresh, or recover.

## 6. Runbook for Detecting and Handling Drift

Drift occurs when desired configuration, state, and actual resources no longer align. Drift can result from manual operations, other automation, cloud service changes, or errors during a previous apply.

A drift runbook should guide:

1. Identify the alert or scheduled plan that detected drift.
2. Record resource addresses, IDs, environment, and change timestamps.
3. Compare Terraform state, Git configuration, and actual attributes from the provider.
4. Inspect cloud audit logs to identify which principal or automation made the change.
5. Determine whether the change was approved and has an owner.
6. Classify drift: legitimate, unintended, emergency, or provider/service self-adjustment.
7. Decide whether to update code, restore configuration, import/move resources, or transfer ownership.
8. Generate a new plan, review, and apply via the change workflow.
9. Verify resources and update the incident/change record.

Do not automatically apply every plan that detects drift. A plan may propose sweeping changes due to stale configuration, stale state, or provider version shifts. Understand the root cause before bringing infrastructure back to desired state.

## 7. Recovery Guide for Terraform State

State is critical data and may contain sensitive information. Recovery guides must distinguish state recovery from infrastructure or application data recovery.

### Pre-Incident Information Needed

- backend type and official recovery documentation;
- state key/workspace and owner;
- versioning/snapshot mechanisms, retention, and encryption;
- personnel authorized to restore and approval workflows;
- how to verify lineage, serial, and snapshot provenance;
- secure backup storage location and read permissions;
- how to halt pipelines/writers and inspect state locks;
- contacts for cloud/backend owners.

### General Recovery Workflow

1. Stop all pipelines and operations capable of writing state to the same scope.
2. Confirm the right backend, key, workspace, and environment.
3. Preserve the current state, logs, plan artifacts, and incident details.
4. Select a recovery point prior to the error; verify lineage, serial, and contents.
5. Restore using verified backend/versioning mechanisms.
6. Reconcile resource addresses and IDs in state against inventory/actual cloud state.
7. Run a refresh-only plan to observe drift once scope is understood.
8. Import missing resources or handle deleted/transferred resources per workflow.
9. Generate a new normal plan and review all create/update/replace/destroy actions.
10. Apply only after owner approval and recovery plan verification.
11. Verify state, resources, data, and service health, then re-enable pipelines.

### Commands Requiring Caution

```shell
# Read current state from backend
terraform state pull

# Push verified state file to current backend
terraform state push ./recovery/known-good.tfstate

# Observe changes read by provider from infrastructure
terraform plan -refresh-only
```

These commands are illustrative; verify backend, permissions, versions, and input files before running. `terraform state push -force` bypasses certain lineage/serial protections and should never be a default step. Never remove a state lock before confirming the process holding the lock has stopped.

### State Recovery Does Not Restore Data

Databases, volumes, object storage, and encryption keys have separate backup/restore procedures. Recovery guides must link to corresponding instructions and state dependency restoration order. After restoring state, verify data and services; Terraform reading state does not prove the application is working.

## 8. Recovery Guide for Resources and Services

When resources are deleted, replaced, or corrupted, assess resource type and data loss severity before running IaC.

A recovery guide should identify:

- resource ID/name, account, region, and owner;
- whether the resource holds data or is reproducible;
- appropriate snapshots/backups and recovery point timestamps;
- agreed service RPO/RTO or recovery objectives;
- prerequisite dependencies such as networking, IAM, keys, and DNS;
- restoration order and check conditions for each step;
- how to re-establish accurate state bindings;
- traffic shifting or cutover plans;
- how to verify integrity, access, monitoring, and new backups.

For databases, do not check only that resource status is `available`; verify data, replication, access permissions, application connectivity, and ongoing backup capability. For networking/DNS, verify routes, security policies, resolvers, TTLs, and consumers. For IAM, verify principals, trust relationships, and least privilege.

## 9. Managing Secrets in Documentation and Runbooks

Operational documentation is read by many people and retained long-term. Never place the following values in Markdown, examples, or screenshots:

- access keys, passwords, API tokens, and session tokens;
- private keys, certificate private material, and recovery codes;
- unprotected Terraform state or plan contents;
- secret values in command lines, environment dumps, or debug logs;
- backend authentication credentials or service accounts.

Instead, record secret reference names, secret manager paths/identifiers per organizational conventions, required permissions, and how to verify access without displaying values. For example: "Retrieve `payments/production/db-admin` from the secret manager using the deployment job's workload identity" rather than writing passwords into a runbook.

### Rules for Commands in Documentation

- Use clear placeholders such as `${ENVIRONMENT}` or `<WORKSPACE>` and explain how to determine values.
- Do not instruct operators to paste secrets into command arguments when safer secret manager methods exist.
- Do not enable shell tracing for commands handling credentials.
- Specify where artifacts are stored and required access permissions.
- If an older document inadvertently contains a secret, treat it as a secret exposure incident: revoke/rotate, fix the document, and audit history per policy.

## 10. Handing Over Responsibility Between Teams

Handover occurs when a service transitions from build to operations, when a team assumes ownership of a shared module, or when personnel/on-call rotations change. Handover is complete only when the receiving team understands the scope, holds appropriate permissions, and accepts accountability.

### Handover Contents

| Item | Information to Hand Over |
|---|---|
| Scope | Services, environments, root modules, resources, and what is out of scope |
| Ownership | Technical/business owners, maintainers, on-call, and escalation |
| Repository | Internal URLs, branch policies, CODEOWNERS, and active releases/tags |
| State/backend | Backend, key/workspace, locking, backups, retention, and access permissions |
| Dependencies | Provider/module versions, shared services, APIs, and consumers |
| CI/CD | Pipelines, runners, identities, approvals, concurrency, and artifact retention |
| Security | Secret references, IAM roles, policies, exceptions, and audit logs |
| Operations | Plan/apply schedules, drift detection, alerts, dashboards, and maintenance windows |
| Recovery | Backup/restore guides, RPO/RTO, incident contacts, and drill results |
| Known issues | Known drift, technical debt, limitations, and pending changes |
| Open work | Change requests, incident follow-ups, deprecations, and deadlines |

Never hand over personal credentials or share secrets through documentation. The receiving team must be granted permissions via IAM/RBAC and secret managers under individual or team identities.

### Confirming Acceptance

The receiving team should confirm they:

- understand and agree to scope/ownership;
- can read necessary repositories, pipelines, state metadata, and dashboards;
- hold appropriate role-based plan/apply permissions;
- know how to request approvals and escalate;
- have read deployment, drift, and recovery runbooks;
- have practiced a non-destructive operation in an appropriate environment;
- know known issues and open actions;
- know who to contact during an incident.

If the receiving team lacks permissions or does not yet understand how to recover state, do not formally transfer production responsibility as a mere formality. Document gaps, remediation owners, and deadlines before acceptance takes effect.

## 11. Assigning Responsibilities with RACI

RACI clarifies who executes, who holds ultimate accountability, who is consulted, and who is informed.

| Activity | IaC Maintainer | Service Owner | Platform/SRE | Security | Change Approver |
|---|---|---|---|---|---|
| Maintain modules and configurations | R | C | C | C | I |
| Confirm service impact | C | A/R | C | I | I |
| Maintain backend and pipelines | C | I | A/R | C | I |
| Review policy and secret controls | R | C | C | A/R | I |
| Approve production changes | C | R/C | C | C | A |
| Recover state/backend | R | C | A/R | C | I |
| Verify service health | C | A/R | R | I | I |
| Accept handover | R | A | R | C | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is a reference example; each activity should have one clear Accountable role. Organizations must adapt the matrix to team structures and internal policies.

## 12. Document Versioning and Lifecycle Management

Documentation evolves alongside source code, dependencies, and operational workflows. Each critical document should record:

- owner/maintainer;
- creation date and last review date;
- applicable version or release scope;
- status: draft, active, deprecated, or archived;
- brief changelog for changes affecting operations;
- links to related issues/changes/decisions.

### When Must Documentation Be Updated?

Update runbooks when:

- backend, state keys, or workspaces change;
- CLI, provider, or module versions alter operations;
- pipelines, identities, approvals, or concurrency change;
- resource ownership or dependencies change;
- backup/restore procedures or RPO/RTO change;
- an incident reveals a missing or misleading step;
- contacts, escalations, or dashboards are no longer accurate.

Update documentation in the same pull request or change record whenever code changes directly affect operations. If simultaneous updates are not possible, create a follow-up with an owner and deadline instead of leaving stale docs indefinitely.

### Periodic Reviews

Review frequency depends on criticality. Production, recovery, and security runbooks require more frequent verification than general explanatory docs. Quarterly reviews or pre-drill reviews can be used, provided someone verifies the content remains accurate.

Do not check only the last-modified date. A recently edited document can still be inaccurate if never tested. Verify commands, permissions, paths, artifacts, and actual results in a safe environment.

## 13. Rehearsing Runbooks and Recovery

An untested recovery guide does not prove an organization can recover. Rehearsals uncover missing permissions, unusable backups, overlooked dependencies, and unclear instructions.

Types of rehearsals:

- **Walkthrough:** the team reads through each step, identifying owners and required decisions without touching systems.
- **Tabletop exercise:** simulate an incident scenario and require teams to coordinate decisions.
- **Sandbox restore:** restore state or data from backups in an isolated environment.
- **Controlled failover:** test shifting services following an approved plan.
- **Operational rehearsal:** run a low-risk change strictly following the runbook to test the workflow end-to-end.

Each rehearsal should record:

- objective and scope;
- participants and observers;
- backup/recovery point used;
- execution time against target;
- failed steps or missing information;
- impacts and safe abort procedures;
- improvement actions, owners, and deadlines.

Never rehearse restores by overwriting production state or deleting live user-serving resources. Use isolated environments or prepared copies, unless conducting a planned production exercise with dedicated approvals and safeguards.

## 14. Sample Example: Runbook for Unexpected Destroy in a Plan

**Objective:** handle cases where a production plan proposes deleting one or more resources outside the requested change scope.

**Trigger:** reviewer or policy gate detects a `destroy` action in the plan.

**Roles:** IaC maintainer investigates; service owner confirms impact; change approver decides whether to proceed.

**Preconditions:** confirm the exact commit, workspace, backend, plan artifact, and requester. Do not apply before understanding the root cause.

**Steps:**

1. Stop the apply job and preserve the plan artifact and logs.
2. Identify affected resource addresses, IDs, actions, and dependencies.
3. Compare the current commit against the previous version; inspect refactors, module inputs, and provider versions.
4. Inspect state, refresh results, and cloud inventory to verify whether resources still exist.
5. Check whether resource addresses changed without a declared `moved` block.
6. Determine whether the destroy is a legitimate request, drift, state mismatch, or config bug.
7. If unclear or posing data risks, hold the pipeline in a stopped state and escalate to owners.
8. Fix configuration/mappings in a separate pull request or generate a new plan after verification.
9. Re-review the entire plan; require fresh approval if artifacts or content changed.
10. Apply only once destruction is clearly explained and explicitly approved.

**Expected result:** no unintended resource deletion; root cause recorded; new plan reflects only approved changes.

**Stop conditions:** unknown resource ID, signs of state corruption, lack of owner confirmation, or plan impacting out-of-scope data or shared infrastructure.

## 15. Sample Example: Handing Over an IaC Service to Operations

A platform team builds a network module and deployment pipeline for a service. Before handover, the team must prepare:

1. Service overview page with owners, repository, root modules, and environments.
2. Dependency diagram covering VPC/VNet, subnets, routes, firewalls, DNS, and consumers.
3. Backend/state metadata, locking, backups, and role-based access permissions.
4. Plan/apply pipelines, protected environments, workload identities, and approvals.
5. Deployment, drift, incident, state recovery, and emergency change runbooks.
6. Dashboards, alerts, cloud audit logs, and contacts/escalation.
7. List of known issues, policy exceptions, and pending changes.
8. A walkthrough session and a non-destructive plan execution performed by the receiving team.

The receiving team confirms they can locate docs, read plans, identify owners, request approvals, and know how to halt upon unexpected destroys. After acceptance, ownership, on-call schedules, and permissions are updated per organizational workflow.

## 16. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Having only an architecture README | On-call staff do not know how to handle specific scenarios | Add task- and incident-oriented runbooks |
| Runbook omits environment/state | Commands may target production or the wrong workspace | State scope and pre-action verification steps |
| Commands lack expected results | Operators cannot tell if a step succeeded | Document expected outputs/checks and stop conditions |
| Docs contain real secrets | Increases credential exposure risk | Use secret references and dedicated identities |
| Recovery guide never rehearsed | Backups or permissions may be unusable | Run periodic walkthroughs and restore tests |
| Handover consists only of a repo link | New team lacks ownership, permissions, and context | Use an acceptance checklist and confirm accountability |
| Docs not updated after incidents | Operational mistakes recur | Tie runbook update follow-ups to post-incident reviews |
| No owner assigned to documentation | Outdated content goes unfixed | Assign maintainers and review cycles |
| RACI has multiple Accountable roles | Unclear who makes the final decision | Designate one A role per activity |
| Uncontrolled live drills on production | Risk of outage or data loss | Use sandboxes or dedicated production exercise plans |

## 17. Recommended Practice Workflow

When preparing to hand over an IaC root module to an operations team:

1. Define scope, owners, repository, root module, state, and environments.
2. Update architecture, dependency, and resource ownership diagrams.
3. Write operator guides for plan/apply and routine tasks.
4. Write runbooks for drift, policy violations, apply failures, and emergency changes.
5. Write recovery guides for state, data backups, and dependent services.
6. Verify documentation contains no secrets or sensitive state.
7. Confirm the receiving team holds role-appropriate permissions and knows how to request approvals.
8. Conduct a walkthrough or rehearse a representative scenario.
9. Document known issues, open actions, escalation paths, and acceptance.
10. Assign owners, review schedules, and mechanisms to update docs after changes/incidents.

## 18. Self-Check

Before accepting operational ownership of a production IaC system, answer:

- Which root modules manage which environments and states?
- Who are the technical owner, service owner, approvers, and on-call responders?
- Which pipelines are authorized to plan/apply, and with which identities?
- Where are secrets referenced, and how is access verified without viewing values?
- When a plan proposes an unexpected destroy, at which step does the runbook require halting?
- Where are state backups stored, who is authorized to restore, and when was the last restore test?
- If a resource exists but is missing from state, what is the import/reconciliation procedure?
- Which dashboards, alerts, and cloud audit logs support incident investigation?
- What must the receiving team demonstrate before signing acceptance?
- Who is responsible for updating documentation after module or pipeline changes?

Operational documentation, recovery guides, and handovers turn IaC code into a system multiple teams can maintain together. When every workflow defines clear scope, owners, preconditions, execution steps, verification criteria, and escalation paths, organizations reduce reliance on tribal knowledge and strengthen safe operations, recovery, and transitions.
