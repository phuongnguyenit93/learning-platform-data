# Standardizing Infrastructure Change Review Rules

Infrastructure as Code (IaC) brings infrastructure configuration into the software development lifecycle. A change in a repository can create servers, open network ports, grant access permissions, modify databases, or delete resources currently serving users. Therefore, IaC reviews must verify the intent in code, the change plan the tool expects to execute, and the operational impact after deployment.

Standardized infrastructure change review rules help multiple teams evaluate changes against the same criteria. The rules must define who is responsible, which changes require specialist approval, what evidence is mandatory, how plans are evaluated, and how exceptions are handled. When standards are unified, teams reduce uncontrolled changes and can trace why a change was approved.

## 1. Objectives of IaC Review

IaC review is not just about finding syntax errors or checking code style. Reviewers must confirm that the change:

- Addresses the right need and stays within the requested scope.
- Produces the intended resources and expected behavior.
- Does not expose data, secrets, or unintended access permissions.
- Does not cause unapproved disruption to running workloads.
- Fits within quota, capacity, and budget constraints.
- Complies with architecture, security standards, and organizational policies.
- Can be tested, deployed, observed, and recovered.
- Has a clear owner after deployment.

A change can be valid in Terraform syntax yet unsuitable for architecture or policy. For example, a security group opening an SSH port to the Internet may pass validation but remains a high-risk change. Reviews must evaluate the operational and security meaning of the change.

## 2. Scoping and Classifying Changes

Before reviewing, it is necessary to understand which components the change affects and its level of risk. Changes can be classified by impact:

| Change Category | Examples | Appropriate Review Level |
|---|---|---|
| Small, low-risk changes | Tags, descriptions, non-sensitive outputs | Standard review and automated checks |
| Workload configuration changes | Instance types, replica counts, service parameters | Review by workload owner and plan inspection |
| Network changes | CIDR, routes, firewalls, DNS, endpoints | Review by network/security owner and connectivity impact assessment |
| Identity/permission changes | IAM roles, policies, trust relationships, service accounts | Specialist security review and least privilege check |
| Persistent data changes | Databases, buckets, volumes, backups, retention | Review by data owner and protection/recovery plan |
| State or module structure changes | State splitting, moving resources, backend, module interfaces | Review by platform owner and migration plan |
| Replacing or deleting critical resources | Production databases, network hubs, keys | High-risk review, explicit approval, and rollback/restore plan |

This classification is a guideline for building policy. Organizations need to define specific thresholds based on system criticality, compliance requirements, and disruption tolerance.

## 3. Who Is Responsible for Reviewing?

An infrastructure change often involves multiple roles. Not everyone needs to review every pull request; reviewers should be assigned according to the type of change.

| Role | Responsibility in Review |
|---|---|
| Author | Describe the need, scope, risks, testing approach, and deployment plan |
| Code owner/module owner | Evaluate design, module interfaces, and impact on owned components |
| Platform/infrastructure reviewer | Check architecture, state, dependencies, operability, and consistency |
| Security reviewer | Evaluate IAM, network exposure, encryption, secrets, and trust policies |
| Data/service owner | Evaluate backups, retention, migrations, downtime, and impact on data/workloads |
| Approver/release owner | Confirm release conditions, deployment window, and apply authorization |

One person may hold multiple roles in a small team, but responsibilities must be stated clearly. For high-risk changes, require reviewers with appropriate domain expertise who are not the change author.

## 4. Defining Ownership with CODEOWNERS and Repository Rules

A repository may contain multiple modules or environments owned by different teams. A CODEOWNERS file helps designate review teams by path.

Example:

~~~text
# Infrastructure modules
/modules/network/             @platform-network
/modules/identity/            @platform-security
/modules/database/            @data-platform

# Environment roots
/environments/production/     @platform-operations

# Pipeline and policy
/.github/workflows/           @platform-security @platform-operations
/policies/                    @platform-security
~~~

This is an example structure; team names should be replaced with actual teams or handles in the repository. CODEOWNERS must be combined with branch protection to require owner reviews. Simply creating a CODEOWNERS file without enabling review enforcement rules does not guarantee owner approval.

Files that typically require clear owners include:

- Shared network, identity, encryption, and data modules.
- Production root modules and backend/state configurations.
- CI/CD workflows, reusable workflows, and trust policies.
- Policy as code, security rules, and allowed dependency lists.
- Module interfaces used by multiple teams.

When ownership changes, update CODEOWNERS and responsibility documentation simultaneously so review requests are not sent to teams that no longer manage the component.

## 5. Standard Pull Request Workflow for IaC

A pull request should provide enough information for reviewers to understand the change without guessing:

1. The author describes the problem and objective.
2. Identify affected environments, modules, and resources.
3. Submit code changes and update related documentation.
4. Run formatting, validation, tests, and policy checks.
5. Generate a plan in the appropriate environment and store results securely.
6. Reviewers inspect the source code diff, dependencies, and plan.
7. Domain owners approve if the change falls within their scope.
8. Once review conditions are met, merge into the protected branch.
9. The pipeline deploys according to the environment approval workflow.
10. Verify post-deployment and link results back to the pull request.

~~~mermaid
flowchart TD
    A["Create pull request"] --> B["Describe scope and risk"]
    B --> C["Format, validate, test, and policy checks"]
    C --> D["Generate plan in target environment"]
    D --> E["Review source code and dependencies"]
    E --> F["Review plan and impact"]
    F --> G{"Meets requirements?"}
    G -->|"No"| H["Request changes"]
    H --> C
    G -->|"Yes"| I["Owner/approver approves"]
    I --> J["Merge to protected branch"]
    J --> K["Deployment pipeline"]
    K --> L["Verify and store evidence"]
~~~

If code changes after a reviewer has approved, determine whether the new change invalidates previous reviews or plans. Changes to resources, permissions, dependencies, workflows, or plans must be re-reviewed according to policy.

## 6. Minimum Pull Request Contents

A pull request description must state:

- **Purpose:** the problem to be solved or infrastructure capability to be added.
- **Scope:** modules, environments, accounts/projects, regions, and related resources.
- **Impact:** create, update, replace, delete; changes to permissions, networking, data, or cost.
- **Dependencies:** which providers, modules, APIs, or services are affected.
- **Testing:** commands run, validation/test results, and actual checks if applicable.
- **Deployment:** order, window, stop conditions, and accountable owner.
- **Recovery:** backup, rollback, restore, or handling steps if apply fails.
- **Evidence:** links to the plan, policy report, test results, and related tickets.

Example template:

~~~markdown
## Objective
Describe the reason and expected outcome.

## Scope
- Environment:
- Module:
- Resources:
- Account/project and region:

## Expected Impact
- Create:
- Update:
- Replace:
- Delete:
- Security/access permissions:
- Data/availability:
- Cost/quota:

## Testing
- Format/validate:
- Unit/integration/policy:
- Plan:
- Post-deployment checks:

## Deployment and Recovery
- Order/window:
- Owner:
- Stop conditions:
- Rollback/restore:

## Evidence
- Plan artifact:
- Test report:
- Ticket/approval:
~~~

This template should be adapted to the organization's workflow. For small changes, the content may be condensed, but it must still retain enough information for evaluation.

## 7. Reviewing Source Code Diffs

Reviewers should read diffs in order from intent to detail:

1. Confirm the objective aligns with the agreed ticket or requirement.
2. Check whether the changed files belong to the right module and environment.
3. Inspect new or modified resources, modules, data sources, variables, outputs, and lifecycle rules.
4. Check dependencies, provider versions, module sources, and lock files.
5. Look for changes that could widen permissions, create public endpoints, or disable protections.
6. Check state addresses, backends, and refactoring impacts.
7. Confirm tags, owner, cost center, and operational metadata.
8. Read tests and policies to understand what has been verified.

Do not review only added lines. A deleted line can remove encryption, backups, logging, or deletion protection. Renaming a variable or output can break multiple consumers even without creating a new resource.

## 8. Reviewing the Terraform Plan

The plan shows how the tool expects to change the system after reconciling configuration, state, and actual status. Reviewers need to read both the summary and the details:

- Number of resources created, updated, replaced, and deleted.
- Resource addresses and old/new attributes.
- Reasons why the provider requires replacement.
- Create-before-destroy or destroy-before-create ordering.
- Dependency changes propagating to other resources.
- Output changes used by other modules or root modules.
- Whether unknown or computed values affect the decision.
- Whether the plan targets the right backend, workspace, account/project, region, and commit.

Common symbols in a Terraform plan:

| Symbol | Meaning |
|---|---|
| + | Create new |
| ~ | Update in-place |
| - | Destroy |
| -/+ | Destroy and then create replacement |
| +/- | Create replacement and then destroy |

Do not judge a plan solely by the count of changes. A single change to an IAM trust policy or route table can have a larger impact than dozens of tag updates.

Plan artifacts may contain sensitive information. Store them only in access-controlled repositories, linked to the commit SHA and run ID; never paste full plans into public comments or logs readable by unauthorized parties.

## 9. Impact-Based Risk Assessment

A simple matrix can be used to determine the review level:

| Risk Level | Indicators | Review Conditions |
|---|---|---|
| Low | Metadata, tags, descriptions, or changes not affecting behavior | One appropriate reviewer and automated checks |
| Medium | Workload configuration, scaling, endpoints, or storage without critical data | Module/workload owner and plan review |
| High | IAM, network exposure, encryption, databases, state, or changes with downtime | Specialist reviewers, policy checks, and deployment/recovery plan |
| Very High | Deleting/replacing production data, administrative permission changes, backend/state migrations, or broad changes | Multiple stakeholders, separate approval, verified backup/restore or rollback |

Risk levels should be based on impact and recoverability, not just diff line count or resource count. A change can be small in code yet huge in consequence.

## 10. Security Checks Required During Review

For any infrastructure-related change, reviewers must inspect:

- IAM roles, policies, trust relationships, and impersonation permissions.
- Public IPs, ingress/egress, firewalls, routes, and endpoints.
- Encryption at rest, encryption in transit, and key policies.
- Whether secrets are retrieved from a secret manager or hardcoded in code.
- Logging, auditing, backups, retention, and deletion protection.
- Whether service accounts and workload identities follow least privilege.
- Whether providers/modules/actions come from trusted sources and versions.
- Whether the pipeline grants tokens or credentials to untrusted sources.

Changes that broaden permissions or disable protections require an explanation of the reason, scope, expiration if an exception, and accountable owner. Reviewers should not approve a change simply because the pipeline reported no errors.

## 11. Checking State, Modules, and Dependencies

Structural IaC changes can affect state and consuming modules:

- Changing a resource address may cause Terraform to propose destroy/create if proper migration is missing.
- Splitting state can alter backends, read permissions, and deployment order.
- Changing outputs or data types can break consumers.
- Upgrading module/provider versions can change resource schemas or behavior.
- Changing module sources or unpinned dependencies can make deployment results non-reproducible.

Reviewers must verify:

1. Are `moved` blocks, imports, or state migrations needed?
2. Does the state have backups and locking according to the backend mechanism?
3. Which root modules use this output or module interface?
4. Are dependencies pinned to appropriate versions/tags/commits?
5. Is there a consumer migration plan if the interface has breaking changes?
6. Does the post-refactor plan avoid unintended resource deletion or recreation?

Do not accept state changes based solely on assumptions that actual resources will remain intact. A plan and before/after mapping evidence are required.

## 12. Cost and Quota Evaluation

IaC reviews must consider financial and capacity impacts:

- Do new resources increase recurring costs?
- How much do machine type, storage capacity, or replica count changes impact costs?
- Are temporary resources created during replacement or parallel deployment?
- Are quotas and headroom sufficient in the target account/project/region?
- Are there increases in data transfer, request, logging, backup, or licensing fees?
- Are owner, service, environment, and cost center tags complete?
- Do budgets or forecasts need updating?

Cost estimates must state assumptions regarding runtime, load, region, and discounts. If exact estimates are not possible yet, clearly state what is undetermined rather than ignoring financial impact.

## 13. Testing and Policy Evidence

A pull request should link check results proportionate to its risk:

| Check | Required Evidence |
|---|---|
| Format/lint | Command output and tool version |
| Validate | Validation output and initialized providers/modules |
| Unit test | Test cases, assertions, and results |
| Policy as code | Policy report, violations, and exceptions |
| Integration test | Test environment, resource scope, connectivity results, and cleanup |
| Plan review | Plan summary, commit SHA, backend/workspace, and digest |
| Security check | Results of secret, IAM, network, and dependency checks |
| Post-deploy verification | Health checks, API checks, and service status |

A green status check is meaningful only if it ran on the exact commit and from a trusted workflow. Never reuse old test results for a modified commit.

## 14. Approval Rules and Branch Protection

Branches used for production deployments should be protected:

- Require pull requests and reviews before merging.
- Require owner reviews for sensitive paths.
- Require status checks from trusted pipelines.
- Dismiss stale approvals when new commits alter approved content.
- Restrict force pushes, branch deletion, and bypass permissions.
- Tie production deployments to protected environments.
- Require authorized personnel to approve the plan and deployment window.
- Record the actor, reviewer, approver, commit, and plan digest.

Approvals must be tied to specific content. If the plan changes after approval, it must be re-reviewed. If the commit changes, checks and approvals must be re-evaluated according to policy.

One person should not author, approve, and deploy high-risk changes without additional controls. In small teams, cross-review or approval from the related system owner can be applied.

## 15. Handling Emergency Changes

Incidents may require infrastructure changes faster than the standard review workflow. An emergency workflow needs exceptions while maintaining traceability:

1. Identify the incident, impact severity, and reason an immediate change is needed.
2. Designate an accountable owner and emergency approver.
3. Limit the scope and duration of the change.
4. Record commands, plans, API events, and execution evidence.
5. Check state after the change and confirm service recovery.
6. Create a pull request updating IaC so source code reflects the accepted state.
7. Conduct a post-incident review and add controls if necessary.

Emergency changes must not remain outside source code indefinitely. Failing to update IaC can cause the next apply to overwrite the change or create hard-to-explain drift.

## 16. Distinguishing Review, Approval, and Apply

These three steps serve different roles:

- **Review:** evaluating code content, plans, risks, and evidence.
- **Approval:** confirming an authorized person accepts the change under policy.
- **Apply:** executing the change using an identity with permissions on the target environment.

A reviewer may verify technical correctness without having authority to approve budgets or production windows. An approver should not substitute for specialist review without sufficient technical information. The apply job must verify the commit, plan artifact, and environment gate before assuming privileges.

~~~mermaid
flowchart LR
    A["Author"] --> B["Technical review"]
    B --> C["Risk / policy review"]
    C --> D["Authorized approval"]
    D --> E["Apply identity"]
    E --> F["Deployment"]
    F --> G["Verification and audit"]
~~~

## 17. Sample Decision Criteria

Reviewers can use the following questions to make a decision:

| Question | If the Answer Is No / Unclear |
|---|---|
| Are the objective and scope of the change clear? | Request the author to expand the description |
| Have module and resource owners reviewed? | Route to the appropriate owners |
| Does the plan match the intent and current commit? | Regenerate and review the plan |
| Are there replace/delete operations or sensitive permission changes? | Require in-depth risk evaluation |
| Are state, dependencies, and output contracts affected? | Add migration plan and consumer impact |
| Are tests and policy checks sufficient for the risk level? | Add tests or evidence |
| Are quotas, budgets, and the deployment window appropriate? | Pause to adjust or request approval |
| Is there a recovery plan and post-deployment owner? | Add operational plan |

Review outcomes should belong to one of clear statuses: approved, changes requested, or rejected. Generic comments like "looks good" are insufficient for high-impact changes without stating the verified conditions.

## 18. Recording Decision Trails

To support auditing and investigation, the repository or change management system should retain:

- Pull request ID and commit SHA.
- Author, reviewers, and approvers.
- CODEOWNERS who participated in the review.
- Plan digest and target environment.
- Test, policy, and security reports.
- Related tickets or change requests.
- Apply timestamp, cloud identity, and result.
- Approved exceptions, approver, and expiration date.

Do not store secrets, tokens, or sensitive state in pull request descriptions. Artifacts such as plans and reports require appropriate access control, retention, and auditing.

## 19. Principles for Standardizing Review Rules

- Classify changes by impact and recoverability.
- Assign owners for modules, environments, workflows, policies, and shared resources.
- Require pull requests to state objective, scope, risks, testing, and recovery plan.
- Review both source code diffs and plans; do not rely solely on validation.
- Escalate review depth for IAM, networking, data, state, and replace/delete operations.
- Check dependencies, module interfaces, quotas, budgets, and operational impact.
- Tie approvals to specific commits and plans.
- Protect branches, CODEOWNERS, pipelines, and production environments.
- Maintain an emergency exception workflow and reconcile IaC afterward.
- Store evidence of reviews, approvals, applies, and post-deployment verification.

Standardized review rules ground infrastructure change decisions in clear accountability and evidence. When authors, owners, reviewers, and approvers understand their roles, teams can develop IaC faster while keeping security, data, cost, and availability risks under control.
