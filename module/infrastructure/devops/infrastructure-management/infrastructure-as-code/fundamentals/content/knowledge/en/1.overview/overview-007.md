# How an Infrastructure Change Moves from Proposal to Verification

Infrastructure as Code (IaC) makes it possible to describe desired infrastructure in source code and then use automated tools to create, update, or delete resources. Because of this, an infrastructure change can be treated like a software change: it has a requirement, scope, source code, tests, an execution plan, approval, and verification evidence.

A solid workflow helps answer three questions before and after every change:

- **What are we changing and why?** The request must have clear goals, scope, and acceptance criteria.
- **What will the tool do?** The plan must show which resources will be created, modified, or deleted, along with related dependencies.
- **Does the system operate properly after the change?** Both the actual infrastructure state and the behavior of services running on top of it must be verified.

This article follows a running example: the operations team proposes increasing the minimum number of servers for a production web service from two to three to maintain capacity during peak hours. Similar steps apply to changes in networking, storage, databases, access permissions, or environment configuration.

## Workflow Overview

A change typically passes through the following stages:

```mermaid
flowchart TD
    A["Propose change and define criteria"] --> B["Inspect current state and dependencies"]
    B --> C["Edit IaC code on a dedicated branch"]
    C --> D["Validate code and run tests"]
    D --> E["Generate and review plan"]
    E --> F{"Is the plan approved?"}
    F -- "Not yet" --> C
    F -- "Yes" --> G["Apply change with controls"]
    G --> H["Verify infrastructure and service"]
    H --> I{"Criteria met?"}
    I -- "Not yet" --> J["Investigate, remediate, or recover"]
    J --> H
    I -- "Yes" --> K["Record evidence and close request"]
```

Steps can be automated in CI/CD, yet responsibilities must remain clear: who proposes, who edits code, who reviews the plan, who approves, and who verifies the outcome.

## 1. Proposing a Change with Verifiable Requirements

A request like "increase resources for web" is not actionable enough to implement. It does not state which resources need changing, how much to increase, which environment is affected, or how success will be measured.

A change request should describe at least:

| Element | Question to Answer | Example |
|---|---|---|
| Rationale | What is the current problem? | The service frequently lacks capacity when traffic rises during peak hours. |
| Goal | What is the desired outcome? | Maintain at least three ready web servers serving traffic. |
| Scope | Which environment and components are affected? | Web server group in production; no changes to databases or networking. |
| Constraints | What must remain unchanged? | Keep the maximum limit of six servers and existing network policies. |
| Acceptance criteria | How will the result be measured? | At least three healthy servers, passing health checks, and no abnormal spike in error rate. |
| Risk and recovery | How will issues be handled if something goes wrong? | Revert to the previous configuration if scaling causes errors or exceeds budget. |
| Timing | When is application permitted? | Within an approved change window. |

Acceptance criteria must be observable or measurable. "The system is better" is subjective; "at least three healthy servers and HTTP error rate within operational thresholds" is verifiable.

Requirements should also distinguish technical goals from proposed solutions. If the goal is reducing response latency, adding servers is only one option. The responsible team should inspect load metrics, CPU, memory, queues, and database limits to avoid changing the wrong layer.

## 2. Inspecting Current State, State Files, and Dependencies

Before modifying code, the implementer must understand the current configuration and how IaC manages the resources.

**Read the source code and module structure.** Identify configuration files, shared modules, input variables, outputs, and environment separation. Check whether resources are managed in one place or referenced by multiple modules. Changing a shared module can affect multiple environments.

**Reconcile state with actual infrastructure.** With tools like Terraform, state records the mapping between resource addresses in configuration and resource identifiers provided by the platform. State helps the tool know which resources are managed and plan updates. State does not replace source code describing the desired state.

Identify the state backend, access permissions, encryption, backup versions, and locking mechanism. Multiple users or pipelines writing to the same state without locking can cause inconsistency. State and plan files can also contain sensitive data, so read, storage, and sharing permissions must be restricted.

**Check for configuration drift.** Drift occurs when actual infrastructure differs from the configuration managed in code. Causes can include manual actions, another pipeline, changes outside IaC control, or platform updates. If drift is found, investigate whether the change was intentional before proceeding. Do not automatically overwrite a manual change that may be supporting an incident fix or valid operational need.

**Map dependencies.** A server group may depend on subnets, launch templates, IAM roles, encryption keys, load balancers, and security groups. Modifying one component may force the tool to update or replace another. The implementer must understand creation and destruction order, as well as what happens if a dependency is not yet ready.

At this stage, the team should document key findings on current state and confirm the request is feasible within the proposed scope. If unmanaged resources, unreliable state, or potentially disruptive impacts are discovered, resolve those issues before taking the change to production.

## 3. Translating Requirements into IaC Code Changes

Changes are made on a dedicated branch or a reviewable unit of work. The code must express the desired state while adhering to project structure and conventions.

For the web capacity increase example, the change might simply adjust an input parameter passed to a module:

```hcl
# Before change
module "web_capacity" {
  source   = "../../modules/web-capacity"
  min_size = 2
  max_size = 6
}

# After change
module "web_capacity" {
  source   = "../../modules/web-capacity"
  min_size = 3
  max_size = 6
}
```

This is a simplified example in Terraform syntax. A real module might also take networking, image, access permissions, and scaling policy inputs. The key point is that the code clearly expresses the desired values while preserving constraints outside the request scope.

When editing code, keep these points in mind:

- Prefer existing shared modules and variables; avoid copying configurations that cause environments to drift apart.
- Set environment-specific values via variables or appropriate config files; never embed credentials in code.
- Specify provider and module versions per project conventions to minimize unexpected changes.
- Assess impacts on outputs and downstream modules if a module interface changes.
- Keep changes small, focused, and easy to trace back to the initial request.
- If a resource must be replaced, determine impacts on data, network addresses, identifiers, and service connectivity beforehand.

Do not edit resources directly in the cloud console and then try to update code afterward to match. Out-of-band operations create drift and reduce environment reproducibility. If manual intervention is required during an incident, document, evaluate, and resynchronize managed configuration afterward.

## 4. Validating Code Before Planning

Early validation catches syntax errors, invalid configurations, and security issues before the tool proposes actions on infrastructure.

Depending on the tool and project, a pipeline may run:

1. **Formatting:** normalize code to a consistent style, e.g., `terraform fmt -check`.
2. **Configuration validation:** verify syntax and valid references, e.g., `terraform validate` after initializing the working directory appropriately.
3. **Static analysis:** check naming conventions, deprecated settings, untagged resources, or risky setups.
4. **Security and policy checks:** detect overly broad permissions, inappropriate network ports, hardcoded secrets, or missing encryption.
5. **Module testing:** verify inputs, outputs, and edge cases; where an environment is available, test in development or staging.

Testing should reflect the risk of the change. For example, raising the minimum server count should verify min/max bounds, subnet selection, server launch permissions, and health check behavior. A passing syntax check does not prove the service will operate properly after deployment.

Validation steps should not print secret values to logs. If the tool needs credentials to read state or generate a plan, the pipeline should use a least-privilege identity and short-lived credentials when supported by the platform.

## 5. Generating and Reviewing the Change Plan

A plan describes the actions the tool expects to take when comparing source code, state, and provider data. It is a critical checkpoint before touching infrastructure.

With Terraform, the workflow commonly uses:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

The plan file saves the generated plan so that exact plan can be reviewed and applied. This file must be protected as an artifact that may contain sensitive data.

Reviewers should check:

- Which resources are created, updated, replaced, or deleted?
- Do any resources outside the request scope appear in the plan?
- Does changing an attribute cause a full resource replacement?
- Does the execution order satisfy dependencies?
- Are there changes affecting data, connectivity, access permissions, cost, or availability?
- Does the plan reveal unexplained drift?
- Are there unexpected changes caused by provider, module, or input updates?

In our example, a sensible plan would simply adjust the server group configuration so the minimum count increases from two to three. If the plan shows a database being replaced, a production network being deleted, or an unrelated resource group changing, reviewers must halt and investigate the cause.

Symbols in a Terraform plan indicate proposed actions: create, update in place, or destroy and recreate. Read individual resource details; summary counts at the bottom of a plan are not sufficient to evaluate risk.

If the plan is wrong, return to editing code or input data and generate a new plan. If an approved plan sees changes to code, state, or inputs afterward, generate and review a new plan. A stale plan that no longer reflects current state must not be applied simply because it was previously approved.

## 6. Controlled Approval and Application

Approval should be based on the specific plan, change request, and impact scope. Approvers must have enough context to understand proposed actions, risks, deployment timing, and recovery procedures.

In CI/CD, a common flow is:

- A pull request triggers code checks and plan generation.
- The pipeline attaches a sanitized plan summary for reviewers to inspect.
- Authorized approvers sign off on production changes.
- An apply job uses dedicated permissions scoped to the environment and runs only after approval.
- Execution results are stored alongside the commit and change request ID.

During apply, ensure only one process writes to state at a time. Use a backend supporting state locking and avoid running concurrent apply commands on the same management scope. With Terraform, apply the reviewed plan file:

```bash
terraform apply tfplan
```

Do not use automatic approval for all production changes. Operations capable of deleting or replacing resources, altering access permissions, or affecting data warrant commensurate review. Pipelines should use least privilege and separate planning permissions from apply permissions where system design allows.

If apply fails midway, do not blindly retry repeatedly or edit state manually right away. First determine which resources changed and whether the error came from the provider, permissions, platform limits, or dependencies, then generate a new plan to understand the current state.

## 7. Verifying Infrastructure and Service After Apply

A successful apply only tells you the tool completed operations as it recorded them. It does not prove the entire service satisfies business requirements. Verification requires at least two layers.

**Infrastructure-layer verification:**

- Target resources exist in the right account, project, and region.
- Key attributes match the desired configuration.
- Counts, status, and dependency relationships meet requirements.
- Access permissions, networking, encryption, and governance tags remain appropriate.
- State reflects the newly managed resources without recorded errors.

**Service-layer verification:**

- New servers boot cleanly and pass health checks.
- The load balancer brings healthy servers into rotation.
- Smoke tests or integration tests pass.
- Error rates, latency, CPU/memory utilization, and traffic remain within operational thresholds.
- Logs and alerts show no new errors tied to the change.

In our example, operations confirms at least three healthy servers, verifies the load balancer registers all servers, confirms endpoint checks succeed, and observes stable service metrics over the agreed monitoring window.

Afterward, a fresh plan can be run to check whether any unexpected changes remain. With Terraform, `terraform plan -detailed-exitcode` can help pipelines distinguish no changes, pending changes, and errors. However, results must be interpreted against resource design: dynamic attributes or fields configured to be ignored may cause plans to keep showing intentional diffs. Any remaining diffs must be explained and documented.

If verification fails, the team must isolate the cause and decide whether to fix forward, revert to the previous configuration, or execute the recovery plan. Not every change can be rolled back safely. Schema or data changes may be irreversible; in such cases, fixing forward or restoring from backup may be more appropriate. Recovery procedures must be prepared before applying high-risk changes.

## 8. Recording Outcomes and Closing the Request

Once acceptance criteria are met, the implementer updates the change request with enough detail for others to trace:

- Links to the pull request, commit hash, and relevant module/provider versions.
- Approved plan and approvers.
- Apply timestamp, environment, pipeline/job run, and execution outcome.
- Verification evidence such as resource status, smoke test results, and monitoring charts.
- Remaining discrepancies, handling decisions, and follow-up tasks if any.
- Operational documentation or runbooks requiring updates.

Recording outcomes helps teams know how infrastructure changed, who is accountable, and how to reproduce or investigate when needed. Merged IaC code becomes the controlled description of desired state; subsequent changes follow the same workflow.

## Common Workflow Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Request lacks acceptance criteria | Impossible to conclude whether the change succeeded | Define measurable criteria before editing code. |
| Reading only code without checking state and current infrastructure | Misses drift or unexpected resources | Inspect state, backend, and actual infrastructure. |
| Running validate and applying directly | Syntax errors are caught, but change risks go unreviewed | Generate a plan and inspect actions on every resource. |
| Overlooking replacements or deletions | Causes downtime or data loss | Assess impact, dependencies, backups, and recovery plans. |
| Multiple pipelines writing to the same state | Conflicts and state corruption | Use state locking and concurrency controls. |
| Editing infrastructure manually without updating IaC | Drift reappears on the next run | Document changes and resynchronize source code safely. |
| Relying solely on apply success output | Misses service-layer failures | Verify resources, health checks, smoke tests, and metrics. |
| Sharing plans, state, or logs without controls | Can expose sensitive data | Restrict access permissions, encrypt, and enforce retention limits. |

## Checklist Before Closing a Change

- [ ] Request includes clear rationale, scope, constraints, and acceptance criteria.
- [ ] Current state, state files, drift, and dependencies have been reviewed.
- [ ] IaC code has been reviewed and stays within request scope.
- [ ] Formatting, configuration validation, security checks, and relevant tests passed.
- [ ] Plan was carefully read, explaining all creates, updates, replacements, and deletions.
- [ ] Authorized approvers approved the exact plan to be applied.
- [ ] Apply ran with controls, state locking, and appropriate permissions.
- [ ] Actual infrastructure and service were verified against acceptance criteria.
- [ ] Outcomes, evidence, discrepancies, and follow-ups were documented.

A complete IaC change can be traced from request to commit, plan, apply run, and verification evidence. When each stage has clear inputs, accountable owners, and defined outcomes, teams can reproduce environments consistently, detect drift early, and reduce risk when changing infrastructure.
