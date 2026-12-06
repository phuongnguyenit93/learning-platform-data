# Manual or Automated Approval Based on Risk Level

An Infrastructure as Code (IaC) pipeline can check syntax, scan for security issues, generate a preview, and verify policies before modifying infrastructure. Before execution, however, the team still needs to decide who or what mechanism is authorized to let the change proceed. Updating a tag in a test environment may be low risk, whereas modifying IAM, network routes, or deleting a production database requires stricter scrutiny.

**Risk-based approval is the practice of choosing between automated approval and manual approval based on the scope, impact, and recoverability of a change.** Low-risk, well-scoped changes that pass all checks can be automatically approved by the pipeline. High-impact changes affecting data or security, or changes that are difficult to reverse, require evaluation and approval from an accountable person before apply.

The goal is a CI/CD workflow whose velocity matches the level of risk. Approvals must be tied to a specific commit, environment, plan, and execution identity; decisions must be recorded for future traceability.

## Distinguishing code review, deployment approval, and apply

In CI/CD, an IaC change may pass through multiple checkpoints, each serving a distinct purpose:

| Checkpoint | Question to answer | Deciding person or mechanism |
|---|---|---|
| Code review | Is the configuration correct, clear, and architecturally sound? | Reviewers, CODEOWNERS, or domain specialists |
| Automated checks | Do the code, dependencies, policies, and plan pass required conditions? | CI jobs and policy engine |
| Deployment approval | Is this specific change allowed to affect the target environment right now? | Approver or authorized automation policy |
| Apply | Is the exact approved plan being executed? | Pipeline with a controlled deployment identity |
| Post-deploy verification | Have the infrastructure and services reached the desired state? | Automated checks and service owner |

A reviewed and merged pull request does not automatically mean production deployment is approved. Similarly, a plan passing policy checks does not prove the change aligns with maintenance windows, service readiness, or business requirements at apply time.

With Terraform, workflows typically generate a plan first, save it as an artifact, let people or policies evaluate it, and then run `terraform apply` on that exact saved plan. If the plan becomes outdated or state changes cause Terraform to reject it, a new plan must be generated and re-evaluated as required.

## Why are risk-based decisions needed?

Requiring human click-to-approve for every single change slows down small, repetitive, well-controlled updates. Conversely, auto-applying every valid plan can let a dangerous change hit production without accountable human judgment.

Risk classification focuses review time on changes with high potential consequences. A well-structured workflow typically follows three principles:

- **Automate what is verifiable:** formatting, validation, linting, tests, scans, policy checks, and clear deployment conditions.
- **Require humans where judgment is needed:** changes with broad impact, or affecting data, security, availability, or low recoverability.
- **Record every decision:** whether automated or manual, record which conditions allowed the change to proceed and which version was applied.

Do not rely solely on the number of resources in a plan to determine risk. A one-line change can grant account-wide admin access; a plan creating dozens of test resources may be low risk if isolated and safely deletable.

## Factors used to assess risk

Before selecting an approval mechanism, evaluate at least the following factors:

| Factor | Evaluation question | High-risk indicators |
|---|---|---|
| Environment | Does the change affect development, staging, or production? | Production, shared platforms, or high-availability environments |
| Action type | Does the plan create, update, replace, or delete resources? | Destroy, replace, or high-impact in-place modifications |
| Security | Does it alter IAM, firewalls, public access, encryption, or secret access? | Privilege escalation, public exposure, disabling protective controls |
| Data | Does it affect databases, volumes, backups, or retention? | Deletion, migration, or hard-to-recover data changes |
| Blast radius | How many services, accounts, regions, or user groups are impacted? | Core resources, multiple dependent systems, or multiple tenants |
| Reversibility | Can it be reverted safely and quickly? | Irrecoverable changes or complex manual recovery |
| Certainty | Does the plan contain unknown values, drift, or unclear dependencies? | Unable to fully evaluate actions prior to apply |
| Timing | Is it within a change window or peak traffic period? | Outside allowed windows, near financial close, or major events |
| Evidence | Are tests, policy results, backups, and clear ownership in place? | Missing tests, missing owner, or no recovery plan |

Teams can turn these factors into a risk matrix or risk score. However, define hard-blocking conditions: certain actions such as deleting production data or disabling security controls may always require specialized approval regardless of aggregate score.

## Reference approval matrix

The matrix below serves as a starting example. Each organization must calibrate it to its architecture, compliance needs, service criticality, and existing controls.

| Risk level | Examples | Reference approval approach |
|---|---|---|
| Low | Non-sensitive tag updates in development; updating test modules in isolated scopes | Auto-approve once CI and policy checks pass |
| Medium | Adding staging resources; updating production app config without replacement or permission changes | Auto-approve if explicit conditions are met, or single reviewer/owner approval per policy |
| High | Changing routes, security groups, IAM roles, node pools, or potentially disruptive production resources | Manual approval by owner or specialist group; may require deployment approval |
| Very high | Deleting databases/volumes, changing encryption, opening public access, altering admin permissions, or multi-environment impact | Blocked by default; requires multiple approvers, change record, and clear recovery plan |

An automated rule can allow low-risk changes when all conditions pass. If data is missing, the policy engine fails, or the plan cannot be classified, the pipeline should require review or block according to environment policy.

## Conditions suitable for automated approval

Automated approval means the pipeline decides to let deployment proceed when all predefined conditions are met. This is not bypassing controls. Conditions must be explicit, verifiable, and authorized by the organization.

A change should only be auto-approved when appropriate conditions such as these are satisfied:

- The target environment allows automated deployment, typically development or staging.
- Resources are within a controlled allowlist of resource types and modules.
- The plan contains no unauthorized destroy or replace actions.
- No changes to IAM, public access, sensitive firewalls, encryption, or data policies.
- Policy checks, tests, linting, and required validations all pass.
- The plan was generated from a specific commit with locked inputs.
- State has not changed in a way that invalidates the plan.
- Ownership, deployment history, and error handling procedures exist.
- Resource count, cost, and scope limits are not exceeded.

For example, a pipeline might auto-apply a change adding a `CostCenter` tag to a group of development instances if the plan only updates the allowed tag, makes no permission or network changes, and the policy engine confirms the scope is valid.

Automated approval must be constrained by environment, module, resource type, and action type. Never grant blanket auto-approval to an entire repository simply because most past changes were low risk.

## When is manual approval required?

Manual approval is appropriate when decisions require understanding business context, architecture, or risk tolerance that automated policies cannot yet fully evaluate.

Cases that typically require human approvers:

- Changes to production or shared platforms.
- Plans with destroy or replace actions on critical resources.
- Changes to IAM, security boundaries, public endpoints, routes, or firewalls.
- Changes to databases, storage, backups, retention, or encryption.
- Changes affecting multiple accounts, regions, tenants, or dependent services.
- Plans containing significant `known after apply` values that prevent full impact assessment.
- Unexplained drift or unrecorded emergency changes.
- Policy exceptions, over-budget changes, or deployments outside change windows.

Approvers must have authority and expertise matching the scope. For instance, IAM changes require a security owner; database changes require a database owner; production network changes require a platform/network owner. Approvers should not just look for a green pipeline; they must inspect the plan summary, risky actions, and recovery plan.

## Risk-based approval in CI/CD

A pipeline can be structured into the following stages:

```mermaid
flowchart TD
    A[Commit and pull request] --> B[Format, validate, test, and scan]
    B --> C[Terraform plan]
    C --> D[Policy checks and risk classification]
    D --> E{Risk level?}
    E -- Low and eligible --> F[Automatic approval]
    E -- Medium --> G[Owner review or policy-based approval]
    E -- High or very high --> H[Dedicated manual approval]
    E -- Hard rule violation --> I[Block or exception workflow]
    F --> J[Apply saved plan]
    G --> J
    H --> J
    I --> K[Fix code or request exception]
    K --> B
    J --> L[Post-deployment verification]
```

Core steps:

1. **Code checks:** run formatting, validation, linting, module tests, secret scans, and IaC security scans.
2. **Generate plan:** use the right backend, workspace, account, region, and environment variables.
3. **Evaluate policies:** inspect actions and before/after attributes in the plan.
4. **Classify risk:** determine severity based on resources, actions, environment, data, and blast radius.
5. **Select approval path:** auto-approve if eligible; require reviewer or specialist group if high risk; block if a hard rule is violated.
6. **Apply:** execute the exact saved plan that was evaluated and approved.
7. **Verify:** check resource state, health checks, logs, and metrics, and record the outcome.

If the plan changes after approval, the pipeline must generate a new plan and re-run policy/risk classification. Never carry over an old approval to apply a different plan with unreviewed impact.

## Binding approval to commit, plan, and environment

An approval is only meaningful if it identifies exactly what the person or policy approved. An approval record should link to:

- Commit SHA or IaC code revision.
- Associated pull request or change request.
- Hash or identifier of the plan artifact.
- Backend, state key/workspace, and target environment.
- Account/project, region, and resource scope.
- Terraform/provider/module versions and policy bundle.
- Test results, policy evaluation, and risk classification.
- Approver or name of the automated policy that made the decision.
- Approval timestamp, expiration period, and apply execution identity.

Plan files may contain sensitive data, so avoid attaching them publicly in PRs or sending them over unprotected channels. Show a redacted summary to reviewers and store the raw artifact in an access-controlled store.

Approvals should expire when the commit, input variables, policy bundle, environment, or plan changes materially. If too much time passes and infrastructure state has changed, generate a new plan to re-evaluate.

## Separation of duties and approval authority

Separation of duties reduces the risk of a single individual proposing, approving, and deploying a high-risk change without independent oversight.

An authorization model may include:

| Role | Responsibility |
|---|---|
| Proposer | Writes code, explains intent, provides tests and recovery plan |
| Technical reviewer | Evaluates code, dependencies, plan, and architectural impact |
| Policy engine | Checks automated rules and classifies machine-verifiable conditions |
| Change approver | Authorizes deployment timing and scope per change process |
| Deployment identity | Executes apply with scoped permissions, not a reviewer's personal account |
| Service owner | Verifies the service post-deployment and accepts operational state |

For sensitive environments, the pull request author must not self-approve deployment; someone authorized to edit policies should not grant exceptions to their own changes without independent review. Two approvals from separate teams may be required for critical IAM or data changes.

Not every change requires multiple people. For minor changes in a development environment, one reviewer or an automated policy may suffice. The degree of separation should match the impact and control requirements.

## Configuring manual gates in CI/CD platforms

Many CI/CD platforms provide environment protection or manual job gates. Configuration syntax differs, but the goal is the same: hold the apply step until an authorized person approves.

### GitHub Actions and protected environments

An apply job can reference an environment:

```yaml
jobs:
  apply-production:
    needs: plan-production
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Download approved plan artifact
        uses: actions/download-artifact@v4
        with:
          name: production-tfplan

      - name: Apply saved plan
        run: terraform apply -input=false tfplan
```

In GitHub, required reviewers and environment protection rules are configured in repository or organization settings depending on plan capabilities. When a job references an environment with approval rules, it waits until those conditions are met. The YAML snippet only illustrates binding the job to an environment; it does not define the reviewer list itself.

Downloaded artifacts must be generated from the exact commit and protected. Production pipelines must verify the working directory, Terraform version, backend, and metadata before apply. Never trust an artifact solely because its filename matches.

### GitLab CI/CD and protected environments

GitLab can use `when: manual` jobs and protected environments to control deployments:

```yaml
apply_production:
  stage: deploy
  script:
    - terraform apply -input=false tfplan
  when: manual
  environment:
    name: production
```

Permissions to run the job and deploy to a protected environment are configured in project/group settings. This example shows a job requiring manual action; real configurations must ensure the plan artifact is passed from the plan job with the exact commit and backend.

### Other platforms

Azure DevOps offers approvals and checks on environments or resources; other platforms provide manual gates, protected deployments, or change approvals. Verify the exact semantics of your platform: who can approve, whether approvals expire, whether self-approval is allowed, and whether input changes re-trigger the gate.

## Designing automated approval with policies

A policy engine can automatically allow or deny changes based on the plan and metadata. For example, a policy might allow auto-apply in development if:

- No resources are destroyed or replaced.
- No IAM, security group, public access, or encryption changes occur.
- Only allowlisted resources are modified.
- Count or cost limits are not exceeded.
- All required tests and scanners pass.
- The plan was generated from a merged commit against the right workspace state.

Policies can be written in OPA/Rego, Sentinel, or equivalent engines. Version-control policies and test them against sample plans to ensure they do not accidentally permit dangerous actions.

Conceptual decision logic example:

```text
if policy_check_failed:
    decision = BLOCK
elif environment == "development" and plan_has_only_allowlisted_updates:
    decision = AUTO_APPROVE
elif plan_has_destroy_or_replace or changes_security_boundary:
    decision = REQUIRE_MANUAL_APPROVAL
else:
    decision = REQUIRE_OWNER_REVIEW
```

This is illustrative logic, not syntax for a specific policy engine. Real systems must also handle unknown values, unrecognized resources, time-bound exceptions, and policy engine outages.

### Never auto-approve when evaluation fails

If the pipeline cannot load the policy bundle, read the plan JSON, identify the environment, or gather enough data to classify, do not default to treating the change as low risk.

For mandatory compliance checks, apply fail-closed behavior: block apply when policies cannot be verified. For low-risk advisory checks, an organization may allow proceeding via a defined exception workflow, while recording the failure and compensating controls.

## Change windows and time-based approvals

A plan can be technically safe yet inappropriate to deploy at a specific time. For example, changing routes during peak traffic or upgrading a database right before financial close creates operational risk.

Risk-based approvals should consider:

- Allowed change windows for the environment or service.
- Active incident status and freeze windows.
- Backup, snapshot, or data synchronization schedules.
- On-call team availability during deployment.
- Change ordering across dependent services.
- Rollout halt conditions and rollback/recovery criteria.

An approval can carry an expiration time. If it expires, the pipeline should require re-evaluation rather than applying an old approval to a changed infrastructure state.

## Emergency approval and break-glass

Severe incidents sometimes require changes outside normal schedules. Break-glass is an emergency access or approval mechanism with controlled scope and duration, not a license to bypass all rules.

An emergency process should include:

1. Clear trigger criteria, such as a high-severity incident or risk of data/service loss.
2. Dedicated emergency identity with least-privilege permissions for the needed action and short duration.
3. Independent approver when circumstances allow; if waiting is impossible, mandatory post-change review.
4. Recording the incident ticket, executor, commands or plan, resources, and timestamp.
5. Immediate revocation of break-glass permissions upon completion.
6. Updating IaC code and opening a PR to reflect the new state or recovery decision.
7. Post-incident review to identify root causes and improve processes to prevent recurrence.

Do not use break-glass to skip review out of convenience or to deploy pre-planned changes. Every use must be audited with clear accountability.

## Protecting plans, state, and approval data

Plan files and state can contain sensitive values, resource identifiers, and architectural details. Approval systems may also store comments, identities, and internal evidence.

Protection principles:

- Store plans in an artifact store with restricted access and appropriate retention.
- Never attach plan JSON or state to public PRs.
- Show only filtered summaries to approvers.
- Bind artifacts to commit SHA, environment, backend/state, and policy version.
- Grant plan read access to reviewers who need it; grant apply access to a dedicated deployment identity.
- Never include tokens, passwords, or secrets in approvals, comments, or logs.
- Keep audit records of the person or policy that made the decision, timestamp, and deployment result.

Marking a Terraform variable as `sensitive` restricts display in certain outputs, but does not prevent values from appearing in state or plan files. Protect those artifacts according to their sensitivity level.

## Handling plan changes or staleness after approval

An approval must be bound to a specific plan. If code, variables, providers, modules, policies, or state change after approval, the plan may no longer reflect what was reviewed.

Operational rules:

- If the commit changes, generate a new plan and re-run checks/policies.
- If state changes or Terraform reports the saved plan is no longer valid, halt apply and generate a new plan.
- If the policy bundle updates in a way that affects decisions, re-evaluate the plan against the new policy version.
- If the target environment or account changes, require a new approval for the right scope.
- Never take a plan approved for staging and apply it to production.

With Terraform, `terraform apply tfplan` applies the saved plan rather than generating a new interactive plan. If the saved plan is no longer valid, Terraform may reject it. This is a signal to return to planning and review, not an error to bypass.

## Example: a change passing through two approval levels

Suppose a team adds an ingress rule for a web service. In development, the rule opens TCP/443 only from an internal test CIDR; in production, a similar change modifies a shared security group.

The workflow might look like:

1. Developer opens a PR describing traffic source, port, and consuming service.
2. CI runs format, validate, lint, secret scan, and policy checks.
3. The Terraform plan for development shows a single update within the allowlist, with no IAM or public exposure changes. Policy automatically approves the development apply.
4. Pipeline verifies the health endpoint and records the result.
5. For production, a separate plan is generated from the production backend and variables. Policy classifies the change as high risk because of the shared security group.
6. The network owner reviews the diff and plan; the service owner confirms the change window; an authorized approver approves deployment.
7. The pipeline applies the exact reviewed production saved plan.
8. Connectivity is verified from legitimate sources, and out-of-scope sources are confirmed blocked.
9. Commit, plan identifier, approval, apply identity, and verification results are recorded.

This example shows how the same kind of change can follow different approval paths depending on environment and blast radius. Classification must rely on the actual plan rather than just job names or PR labels.

## Measuring approval process quality

A good approval process balances speed, decision quality, and traceability. You can track:

| Metric | Meaning |
|---|---|
| Approval lead time | Time from plan readiness to approval |
| Automatic approval rate | Percentage of changes auto-approved per policy |
| Manual approval rate | Percentage of changes requiring human review |
| Rejection rate | Percentage of changes rejected or requiring fixes before apply |
| Change failure rate | Percentage of deployments causing incidents or needing recovery |
| Approval expiry rate | Percentage of approvals expiring before apply |
| Policy exception rate | Percentage of changes needing policy exceptions |
| Audit completeness | Percentage of applies with full commit, plan, approval, and deployment records |

Do not aim to raise the automatic approval rate by lowering standards. If approval lead time is high, look for causes such as unclear ownership, hard-to-read plans, false positives, or ambiguous authorization rules. If change failure rate rises, revisit risk classification and approval criteria.

## Common pitfalls

- **Requiring manual approval for every change:** creates queues and slows down small, well-controlled updates. Automate low-risk cases with clear criteria.
- **Auto-applying every green plan:** passing CI does not prove business or timing appropriateness. Evaluate resource type, action, and environment.
- **Using PR titles to classify risk:** actual impact lives in the plan content. Classify based on the plan and trusted metadata.
- **Approval not bound to a plan:** risks applying a different plan than reviewed. Bind approval to a specific commit and artifact.
- **Sharing the same credentials between reviewers and apply:** blurs accountability and widens blast radius. Separate approvers from the deployment identity.
- **Letting proposers self-approve production changes:** weakens independent oversight. Enforce separation of duties by risk level.
- **Never expiring approvals:** old plans may be applied after state or operational schedules shift. Set expirations and require re-planning when needed.
- **Failing open when the policy engine errors:** changes may proceed without evaluation. Choose fail-closed behavior for mandatory policies.
- **Exceptions without owners or expiration:** creates permanent bypasses. Record justification, scope, approver, and expiration date.
- **Using break-glass as routine workflow:** erodes controls. Restrict trigger conditions, permissions, duration, and post-change audit.
- **Skipping post-apply verification:** approval only authorizes deployment, not proof that the service works. Run health checks and store evidence.

## Checklist for designing risk-based approvals

Before putting the process into production, confirm:

- A risk matrix exists based on environment, actions, security, data, blast radius, and recoverability.
- Hard rules block disallowed changes regardless of risk score.
- Automated approval conditions are explicitly defined and scoped by resource, module, and environment.
- Manual approvals route to the right owners and specialist teams.
- Code review, deployment approval, merge, and apply are clearly distinguished.
- Approvals bind to commit, plan, policy version, backend/state, and environment.
- Saved plans are protected and the pipeline applies the exact approved artifact.
- Separation of duties and a least-privilege deployment identity are enforced.
- Approvals expire and are invalidated if inputs or plans change.
- Controlled change windows, emergency paths, and break-glass workflows exist.
- Exceptions carry justification, owner, approval, compensating controls, and expiration date.
- Post-apply checks, audit trails, and process metrics are in place.

## Conclusion

Manual or automated approval based on risk level lets an IaC workflow move quickly on small, controlled changes while preserving independent scrutiny for high-impact ones. Decisions should consider environment, plan actions, security, data, blast radius, recoverability, and evidence quality.

When approvals bind to specific commits, saved plans, and environments—backed by separation of duties, expiration limits, and audit records—pipelines can automate clear-cut decisions while keeping human accountability where judgment matters. This forms the foundation for safe CI/CD integration and sustained control over infrastructure changes.
