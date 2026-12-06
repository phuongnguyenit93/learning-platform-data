# Linking Pull Requests to Plans, Actual Changes, and Work Items

## 1. Why Link Change Artifacts Together?

An infrastructure change typically begins with a work item, is implemented on a source branch, reviewed via a pull request (PR), evaluated with `terraform plan`, and then approved and applied to an environment. After deployment, the team must verify that actual resources changed as planned.

If these steps are not linked, operators struggle to answer basic questions: which request did this change serve, who proposed it, which commit produced the plan, which plan was approved, which pipeline applied it, and what does live infrastructure look like now? During an incident, missing links make investigation and rollback time-consuming.

A strong collaboration workflow maintains an end-to-end traceability chain:

```mermaid
flowchart LR
  W[Work item / Ticket] --> P[Pull request]
  P --> C[Commit SHA]
  C --> T[Terraform plan artifact]
  T --> A[Review / Approval]
  A --> R[Apply run]
  R --> E[Evidence: outputs, tests, actual resources]
  E --> W
```

Every link in the chain needs a searchable identifier tied to the evidence of the next step. The goal is for someone who did not participate in the deployment to trace the change history from the original request all the way to the resulting infrastructure state.

## 2. Role of Each Component in the Traceability Chain

| Component | Role | Information to link |
| --- | --- | --- |
| Work item / ticket | Describes need, rationale, and completion criteria | Request ID, requester, priority, scope, and acceptance criteria |
| Pull request | Proposes source code changes to fulfill the request | PR ID/URL, reviewers, review decision, commits, and related ticket |
| Commit | Freezes source code content at a point in time | Commit SHA, repository, branch, and author |
| Terraform plan | Describes expected Terraform changes | Plan artifact, source commit, environment, workspace, backend, and provider lock |
| Approval | Confirms a specific plan is authorized for deployment | Approver identity, timestamp, decision, reason, and plan hash |
| Apply run | Executes the approved plan | Pipeline run ID, actor, applied artifact, timestamp, and result |
| Post-deployment evidence | Confirms actual outcome | Resource address/ID, outputs, tests, logs, health checks, and ticket update |

The PR describes source code changes, whereas the plan describes expected Terraform impact on state and infrastructure in a specific environment. The apply run records execution, while post-deployment checks confirm the live service behaves as expected. None of these components should be treated as a substitute for the others.

## 3. Starting from the Work Item

A work item or ticket should describe the problem and desired outcome rather than merely stating a technical label for the change. For example, a request to “create a private subnet for the reporting service” should also state:

- Affected environment and system.
- Reason a new subnet is needed and which workloads will use it.
- Planned CIDR, routing rules, and connectivity requirements.
- Security, logging, and monitoring conditions.
- Dependencies on VPCs, NAT gateways, route tables, or security groups.
- Cost impact and IP address limits.
- Post-deployment verification steps and acceptance criteria.

Requests need a unique ID, such as `INFRA-482`. Include this ID in the PR title or description, commit messages, pipeline metadata, and deployment records so systems can link them automatically or operators can look them up manually.

A good work item also identifies the service owner and authorized approvers if the change touches critical environments. If the scope expands beyond the original request, update the ticket or open a follow-up request before deploying.

## 4. Linking the Pull Request to the Work Item

The PR is where reviewers examine source code changes, rationale, implementation approach, and risks. The PR description should contain a direct link to the ticket rather than a vague phrase like “update Terraform”.

Example PR template content:

```markdown
## Work item
- Ticket: INFRA-482
- Objective: Create private subnet for reporting service
- Service owner: Data Platform

## Change scope
- Add private subnet in existing VPC
- Update route table association
- Apply owner and environment tags

## Terraform plan
- Environment: staging
- Workspace: staging
- Plan artifact: terraform-staging-tfplan
- Pipeline run: infra-plan-5831

## Risks and checks
- Does not replace existing VPC
- Verify routes and non-overlapping CIDR
- Verify connectivity from reporting service after apply

## Approval and deployment
- Technical reviewer: pending
- Environment approver: pending
- Apply run: pending
```

These values are examples. In practice, replace them with IDs and links from your operating systems. Never mark approval or apply statuses as complete before those actions have actually finished.

PRs should include links to check pipelines, plan artifacts, or plan review pages. If the platform supports it, automation can surface plan and approval statuses directly inside the PR.

## 5. Binding Plans to the Exact Commit

A plan is meaningful only when you know which configuration revision produced it. Pipelines should record at minimum the repository, commit SHA, PR ID, Terraform version, provider lock file, root module directory, backend, workspace, and input variable set.

Example plan generation in a pipeline:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform show -no-color tfplan > plan.txt
```

The pipeline stores `tfplan` as a protected artifact and associates it with the run's commit SHA. `plan.txt` helps reviewers read the content, while `tfplan` is the saved plan Terraform uses during apply.

Do not generate a plan from one commit and keep it attached to a PR that later receives new commits without regenerating the plan. If PR content changes after a plan was generated, the old plan no longer represents the code under review. Re-run plan on the new commit and review the new artifact.

### 5.1. Distinguish Branch Commits from Deployed Commits

Some CI systems generate plans from a simulated merge commit between the PR branch and target branch; others generate plans from the PR branch's head commit. Once the PR is merged, the resulting commit may differ from the commit that generated the plan.

The workflow must explicitly record which commit produced the plan and the context in which that artifact is applied. If policy requires deploying the exact post-merge commit, the pipeline must generate a plan for the merged commit and perform the corresponding review/approval. Never assume a plan from a PR branch automatically represents merged code.

### 5.2. One Commit Can Produce Multiple Plans

The same commit can produce different plans for dev, staging, and production because backends, workspaces, variables, provider credentials, or live data differ. Thus, commit SHA alone is insufficient to identify a plan.

Each plan must be bound to an environment, workspace, backend/state identity, creation timestamp, and artifact hash. Approval for a staging plan does not implicitly authorize applying a production plan.

## 6. Linking Plan Artifacts and Approvals

A saved plan created with `terraform plan -out=tfplan` holds the computed plan. Reviewers can inspect it via:

```bash
terraform show -no-color tfplan
```

Or export JSON for policy tools to analyze:

```bash
terraform show -json tfplan > tfplan.json
```

Approvals must be tied to the exact artifact that was reviewed. You can compute the SHA-256 of the plan file:

```bash
sha256sum tfplan
```

Record the hash along with commit SHA, PR ID, pipeline run ID, environment, and approver identity. The apply step fetches the exact artifact, verifies the hash, and runs:

```bash
terraform apply tfplan
```

If the hash mismatches, the artifact was replaced, approval expired, or the plan is no longer valid against current state, the pipeline must stop and require a new plan. Never silently generate a new plan and apply it under the old artifact's approval.

`tfplan` files and JSON plans can contain sensitive data. Restrict download permissions, avoid printing them in public logs, set retention limits, and never commit artifacts to the repository.

## 7. Reviewing Plan Content in Context of the Request

Reviewers should compare the plan against the ticket's goals and acceptance criteria. For example, if a ticket requests adding a private subnet, verify the plan confirms:

- Correct VPC and region.
- CIDR does not conflict with existing subnets.
- The new subnet does not accidentally have a direct route to the Internet.
- Route tables and network ACLs match requirements.
- Owner, environment, and cost center tags are complete.
- No out-of-scope resource replacements or deletions occur.
- Cost impact aligns with the request.

If a plan contains operations unexplained by the ticket or PR, require clarification before approving. Do not approve a plan merely because the pipeline is green or the number of resources created/deleted looks small.

For changes touching IAM, security groups, encryption, databases, or storage, require reviewers with relevant domain expertise. High-risk changes may require an approver independent from both the plan creator and PR author.

## 8. Distinguishing Planned Changes, Applied Changes, and Observed State

Three stages should be recorded separately:

| Stage | Evidence | Meaning |
| --- | --- | --- |
| Planned | Saved plan and `terraform show` output | What Terraform intends to do |
| Applied | Apply run, logs, and apply command result | Which actions Terraform executed and how the command ended |
| Observed | Cloud inventory, health checks, outputs, tests, and service logs | What state the live infrastructure/service is actually in |

A plan can be approved yet fail midway through apply. An apply can succeed while the service remains unhealthy due to application bugs or external dependencies. Conversely, an operation may complete, only for live state to be modified manually afterward.

Therefore, do not mark a ticket as “done” merely because the plan was approved or the apply pipeline started. Verify apply results and post-deployment acceptance criteria.

## 9. Recording Actual Changes After Apply

After the pipeline applies the saved plan, record:

- Apply run ID and log link.
- Actor or service identity that executed the apply.
- Start/end timestamps and success/failure status.
- Applied commit SHA, PR ID, and plan artifact hash.
- Workspace, backend/state identity, and environment.
- Changed resource addresses and actual provider-returned IDs.
- Outputs required by dependent systems, handled according to security policy.
- Post-deployment test results and exceptions, if any.

You can use `terraform output` to read output values stored in state after apply:

```bash
terraform output
terraform output -json
```

Outputs are useful evidence, but they do not replace service verification. For example, retrieving a load balancer DNS name does not prove the application is successfully serving requests. Add health checks, connectivity tests, or verification from appropriate monitoring systems.

If an apply fails, record which operations completed, the error message, and state status. Do not assume the entire plan rolled back automatically; Terraform may have already created or updated some resources before failing. Run a new plan and assess current state before proceeding.

## 10. Reconciling Plans with Reality and Detecting Drift

After deployment, live state can diverge from the plan due to manual edits, other automation, or service behavior. Teams need a process to detect and handle drift.

Signs to watch for include:

- Resources modified directly via the cloud console or CLI.
- Resources created outside Terraform within a scope managed by Terraform.
- Resources deleted or having attributes altered after apply.
- Outputs, IP addresses, endpoints, or service states differing from expectations.
- The next plan run detecting changes despite no new commits in the repository.

When drift is detected, do not blindly apply right away without identifying the source. Distinguish unintended changes from intentional emergency changes. If the change is valid, update configurations or management processes to reflect the desired state; if invalid, plan how to bring infrastructure back to standard and review the impact.

Link drift reports to new tickets or incidents, and link commits/PRs if source code updates are needed. This preserves history explaining why live infrastructure diverged from prior configuration.

## 11. Updating PRs and Work Items After Deployment

After apply, update the PR or ticket with actual evidence:

- Approved plan artifact and hash.
- Approval record and approver identity.
- Apply run ID, actor, timestamp, and result.
- Resource IDs or outputs needed by other systems.
- Health check, smoke test, or integration test results.
- Remaining warnings, drift, or follow-up steps.
- Links to relevant dashboards, logs, or change records.

Do not paste secrets, state files, or full JSON plans into PR comments. Provide only links to access-controlled artifact stores and information reviewers/owners need to understand the outcome.

If deployment was partial or needs follow-up work, keep the ticket in an in-progress or blocked state and clearly note remaining steps. If an incident must be opened, link the incident to the PR and pipeline run to preserve the traceability chain.

## 12. Role Assignment and Change Control in Teams

For a trustworthy traceability chain, the team must define who is responsible for each step:

| Activity | Primary owner | Evidence |
| --- | --- | --- |
| Describe need | Requester/service owner | Work item with goal and acceptance criteria |
| Write configuration | Engineer | Commits and PR |
| Generate plan | CI service identity or authorized operator | Plan artifact and metadata |
| Technical review | Reviewer | Comments/decision in PR or review system |
| Environment approval | Authorized approver | Approval record bound to artifact |
| Apply | Deployment pipeline/service identity | Apply run and logs |
| Post-deployment verification | Service owner/operations | Health checks, tests, and ticket update |

For production, separate code authoring, approval, and apply permissions by policy. Pipelines can auto-apply after approval, provided the approval is verified as authentic, unrevoked, and bound to the exact artifact.

Do not share common credentials across engineers to “simplify” tracking. Use individual identities for reviews and dedicated workload identities for pipelines; record the actor of every operation so audits distinguish human decision-makers from executing systems.

## 13. Sample Manifest Linking Work Item, PR, Plan, and Apply

Organizations can store deployment metadata in ticketing systems, CI/CD, or audit stores. Illustrative YAML example:

```yaml
change:
  work_item: INFRA-482
  repository: infrastructure-live
  pull_request: 284
  commit_sha: 7f3a1d9c...
  environment: staging
  workspace: staging
  backend_ref: staging-state/terraform.tfstate

plan:
  pipeline_run: infra-plan-5831
  terraform_version: 1.9.x
  provider_lock_digest: sha256:...
  artifact: tfplan
  sha256: 4b1c...
  created_at: 2026-11-30T09:30:00Z

approval:
  reviewer: reviewer@example.org
  approver: approver@example.org
  decision: approved
  approved_at: 2026-11-30T10:00:00Z

apply:
  pipeline_run: infra-apply-5832
  actor: deployment-service
  artifact_sha256: 4b1c...
  completed_at: 2026-11-30T10:12:00Z
  result: succeeded

verification:
  health_check: passed
  work_item_updated: true
```

These values are mock data illustrating the structure. In real environments, use identifiers and timestamps from actual systems; never write passwords, tokens, access keys, or sensitive values into the manifest. `backend_ref` should contain only a safe identifier, never authentication details.

## 14. Cases Requiring a New Plan and New Approval

A reviewed plan cannot serve as blanket approval for subsequent changes. Generate a new plan and re-review when:

- A new commit alters Terraform configuration.
- Provider versions or `.terraform.lock.hcl` change.
- Input variable sets or environment settings change.
- Target backend/workspace or state changes.
- The plan artifact is replaced or its hash mismatches.
- The saved plan expires per policy or becomes invalid against current state.
- Significant live changes occur after the plan was generated.
- Approval is revoked or the approved change scope is no longer accurate.

If only PR documentation is edited without changing source code or inputs, teams may keep the existing plan if policy permits. Still, verify reviewers are inspecting the exact artifact and that descriptive text does not mask technical changes.

## 15. Common Mistakes When Linking Systems

| Mistake | Consequence | Fix |
| --- | --- | --- |
| PR lacks a work item ID | Business reason for change is unclear | Require ticket linking via template or policy |
| Plan is not bound to commit SHA | Unknown which source code generated the plan | Record repository, commit, and pipeline run in metadata |
| Using a plan from an old commit | Applied content differs from reviewed PR | Regenerate plan after each relevant source change |
| Saving only a plan screenshot | Lacks inspectable, apply-able artifact | Store protected saved plan and human-readable output |
| Approval lacks plan hash | Cannot prove which artifact was approved | Record hash and verify before apply |
| Apply generates a new plan post-approval | Execution result may differ from reviewed plan | Apply the exact approved saved plan |
| Closing ticket right after plan passes | Does not prove resources applied or service works | Complete only after apply and acceptance checks |
| Not recording apply run ID | Hard to trace actor and actual outcome | Record pipeline run, actor, timestamp, and logs |
| Ignoring drift | Live infrastructure diverges from config unnoticed | Schedule drift checks and link incidents or PRs |
| Pasting plan/state into public comments | Can expose sensitive data | Use access-controlled artifact stores and secure links |

## 16. Practical Collaboration Workflow

A sample workflow for infrastructure changes can proceed as follows:

1. Requester opens a work item describing the goal, environment, risks, and acceptance criteria.
2. Engineer creates a branch, updates HCL, and commits with the work item ID in the message or metadata.
3. Engineer opens a PR, links the ticket, explains scope, and notes expected impacts.
4. CI runs formatting, validation, policy checks, and generates a saved plan for the exact commit/environment.
5. CI stores the plan artifact, human-readable output, commit SHA, pipeline run ID, and hash.
6. Reviewer compares the plan against requirements, checking security, data, dependencies, replacements, destroys, and cost.
7. Authorized approver approves the exact artifact; the system records identity, timestamp, and decision.
8. Apply pipeline fetches the artifact, verifies the hash, and runs `terraform apply tfplan`.
9. Operations/service owner verifies live resources, outputs, health checks, and logs.
10. PR/ticket is updated with the apply run ID, result, evidence, and follow-up tasks.
11. If drift or partial deployment occurs, open an incident/follow-up ticket linked to the original PR/pipeline.

This workflow can be automated across different platforms. Regardless of tooling, key identifiers must be preserved end-to-end and approvals must bind to specific plans.

## 17. End-to-End Traceability Checklist

- [ ] Work item describes goal, scope, owner, and acceptance criteria.
- [ ] PR links to the exact work item and explains HCL changes.
- [ ] Commit SHA of the source code generating the plan is recorded.
- [ ] Plan is bound to the exact backend, workspace, environment, and provider lock.
- [ ] Saved plan and readable output are stored with access controls.
- [ ] Reviewers checked create, update, replace, and destroy actions.
- [ ] Approval records identity, timestamp, decision, and plan hash.
- [ ] Apply run uses the exact approved artifact and verifies its hash.
- [ ] Apply logs record actor, timestamp, result, and affected resources.
- [ ] Post-deployment checks confirm live state and acceptance criteria.
- [ ] PR/ticket is updated with evidence and pipeline links.
- [ ] Drift, errors, or remaining work are logged as linked follow-ups.
- [ ] Sensitive artifacts and logs are protected according to policy.

## 18. Conclusion

Linking work items, pull requests, commits, Terraform plans, approvals, apply runs, and post-deployment evidence forms a complete traceability chain for infrastructure changes. The ticket explains why the change is needed; the PR shows the proposed source code; the plan shows what Terraform expects to do; the approval confirms which artifact is authorized to deploy; and the apply run plus post-deployment checks prove what actually happened.

Tie each step to stable identifiers such as ticket ID, PR ID, commit SHA, pipeline run ID, and plan hash. Regenerate plans when commits or environments change, apply the exact approved saved plan, record actors and actual outcomes, and link drift or incidents back to the original request. Doing so keeps team collaboration transparent, speeds up investigations, and makes the full lifecycle of a Terraform change auditable.
