# Placing Policy Checks Before Apply Approval

In a Terraform deployment workflow, policy checks must run after the pipeline has full visibility into the intended changes and before an authorized person approves the apply. Checking too early only sees HCL and can miss actual resource impact; checking after apply loses the ability to prevent a policy-violating change. Therefore, pipelines should combine pre-plan configuration checks with post-plan policy checks before opening the approval gate.

This placement creates an explainable control gate: the pipeline identifies the configuration and environment, creates a saved plan, evaluates security, operational, and cost rules against that exact plan, publishes the results to reviewers, and permits apply only when all mandatory conditions pass. Approvals must be bound to the same commit, environment, and plan artifact that were checked.

## 1. Purpose of Policy Checks in Terraform

Policies are organizational rules used to determine which infrastructure changes are permitted, warrant warnings, or require additional approval. In Terraform modules, policies can apply to:

- Security: encryption, public access, ingress/egress, IAM privileges, secret handling.
- Architecture: approved regions, network boundaries, resource types, naming, and tagging.
- Operations: backups, logging, monitoring, retention, availability zones, and disaster recovery.
- Cost: instance types, sizes, resource counts, budgets, or estimated cost increases.
- Compliance: data residency, workload classification, audit requirements, and internal standards.

Policy checks turn these requirements into repeatable checks in every pull request or deployment. As a result, reviewers do not have to memorize every rule and can focus on context, exceptions, and business impact.

Policies do not replace Terraform validation, testing, plan review, or cloud permission controls. Each layer has its own purpose and must be placed at the right point in the pipeline.

## 2. Where Should Policy Checks Sit in the Pipeline?

A recommended flow:

~~~text
Pull request / commit
        |
        v
Static checks
  fmt, validate, lint, security scan
        |
        v
Terraform init and dependency selection
        |
        v
Create saved plan
        |
        v
Plan-aware policy and cost checks
        |
        v
Publish plan summary and policy results
        |
        v
Human review and protected approval
        |
        v
Verify approved commit and plan artifact
        |
        v
Apply the exact approved saved plan
        |
        v
Post-apply verification and audit
~~~

The key point is that there are two check groups:

1. **Pre-plan checks:** check source/HCL before generating a plan, such as formatting, syntax, module security scans, secret scans, and configuration conventions.
2. **Post-plan policy checks:** check intended changes after Terraform computes the plan, such as which resources will be created/deleted, before/after attributes, cost deltas, and permission scopes.

The approval gate should sit after mandatory policy checks. Reviewers need to see the plan summary, policy results, cost estimate, and warnings before deciding. The apply job runs only when approval is valid and the artifact is still the checked plan.

## 3. Why Are Both Pre-Plan and Post-Plan Checks Needed?

Checking HCL before plan can detect insecure configurations even before cloud credentials are involved. However, HCL does not always reveal the full final outcome:

- Values may be computed from variables, locals, module outputs, or data sources.
- An attribute may be computed by the provider or known only after refresh.
- A change may trigger replacement even when the HCL diff looks like a minor update.
- A resource may be deleted because it is no longer in the configuration.
- Cloud drift outside Terraform can make the plan differ from what reviewers expect.
- Providers and state can influence the actions Terraform proposes.

Conversely, plan-aware checks have data about intended actions but do not replace source checks. For example, hard-coded secrets in HCL or suspicious module sources still need to be caught by scanners before plan.

## 4. Pre-Plan Checks: Inspecting Configuration and Repository

Pre-plan checks typically include:

| Check | Example | Expected Outcome |
|---|---|---|
| Format | `terraform fmt -check -recursive` | HCL follows a uniform format |
| Validate | `terraform validate` | Configuration is valid for initialized providers/modules |
| Lint | Naming rules, deprecated arguments | Detects errors and convention violations |
| Secret scan | Scan for tokens, private keys, passwords | No committed secrets |
| Static security scan | Public storage, broad ingress, weak encryption | Detects risky configurations in source |
| Module/source review | Inspect module sources and versions | Dependencies have clear origins and pinned versions |
| Unit/mock tests | Test inputs, outputs, and module logic | Basic behavior meets expectations |

These steps should run early for fast feedback to contributors. Untrusted pull request jobs should have minimal privileges and never receive production credentials.

## 5. Post-Plan Checks: Inspecting Intended Terraform Actions

After generating a plan, the pipeline can evaluate:

- Resources to be added, modified, replaced, or deleted.
- Security attributes before and after the change.
- Public exposure of networks, storage, or endpoints.
- Newly granted IAM permissions and privilege scope.
- Changes to backups, encryption, logging, or retention.
- Resource counts, instance sizes, and configurations with cost impact.
- Unexpected changes caused by drift or dependencies.

For example, a static scanner might see a storage resource configured as private. However, a plan-aware policy needs to verify the final attribute of the resource being applied, even when values are computed through variables or modules.

## 6. Generating a Saved Plan as Policy Input

In a Terraform CLI workflow, create a plan file:

~~~bash
terraform plan -input=false -out=tfplan
~~~

Then export JSON for the policy engine to read:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

The policy engine must evaluate this exact plan artifact. Do not generate a second separate plan for policies if state, inputs, provider identity, or configuration could change between the two runs. If the plan must be regenerated, policy checks and approval must also re-run on the new artifact.

JSON plans may contain sensitive values and internal details. Pass the file only to protected policy runners, do not print the full JSON to public logs, and apply appropriate retention.

## 7. Policy-as-Code Tools

One or more tools can be used depending on the platform:

| Tool | Common Role | Integration Timing |
|---|---|---|
| Sentinel | Policy-as-code in the HCP Terraform/Terraform Enterprise ecosystem | Policy evaluation during a run after plan and before apply |
| Open Policy Agent (OPA) | Policy evaluation engine on JSON data | After exporting plan JSON or via platform integration |
| Conftest | Runs OPA/Rego policies on JSON/YAML | Policy job in CI after plan |
| Static security scanner | Analyzes HCL/modules/source | Before plan |
| Cost estimation tool | Estimates costs from plans or resource configurations | After plan, before approval |

Exact stage names and configuration methods depend on the CI platform, HCP Terraform/Terraform Enterprise, policy engine, and version in use. What must stay constant is that mandatory policies produce a result before the pipeline permits approval/apply.

## 8. Sentinel and Policy Evaluation in HCP Terraform

In HCP Terraform or Terraform Enterprise, Sentinel policies can be organized into policy sets and attached to appropriate workspaces/projects. Policies are evaluated during a run after the plan is generated. Results can be categorized by enforcement level such as advisory, soft-mandatory, or hard-mandatory depending on configuration and platform version.

- **Advisory:** provides warnings and information for reviewers to consider; typically does not block the run.
- **Soft-mandatory:** can allow overrides by authorized users under organizational procedures; the reason must be recorded.
- **Hard-mandatory:** violations block the apply process and cannot be bypassed via normal approval.

Choose the enforcement level based on the consequences of a violation. For example, missing a descriptive tag may be advisory; opening storage publicly or granting broad admin permissions outside policy may be hard-mandatory.

Do not use soft-mandatory as the default for every critical rule. Overrides must have clear authority, justification, an accountable person, and an audit trail.

## 9. OPA and Conftest in CLI Pipelines

OPA lets you express policies in Rego and evaluate JSON plans. A CLI pipeline might include these steps:

~~~bash
terraform plan -input=false -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
~~~

The Conftest command in the example must be adapted to the repository's policy layout and tool version. The policy runner must read the exact JSON exported from the saved plan that the apply job will use.

For example, a policy might check that resource changes do not include a destroy action in the production environment. The actual policy needs to properly understand the `resource_changes` structure, resource addresses, action lists, and unknown/null values in the JSON plan; do not write rules based merely on text strings from the plan summary.

## 10. Examples of Rules to Check

A practical policy set is often divided by topic:

| Policy Group | Example Condition | Suggested Enforcement |
|---|---|---|
| Region | Resources may only be created in approved regions | Hard-mandatory |
| Encryption | Storage/databases must enable standard encryption | Hard-mandatory |
| Public access | Do not open storage or databases publicly without an exception | Hard-mandatory |
| Network ingress | Do not allow ingress from all addresses to administrative ports | Hard-mandatory |
| IAM | Do not grant wildcard admin permissions to regular workloads | Hard-mandatory |
| Backup | Critical databases must have minimum backup/retention | Hard-mandatory |
| Tags | Require owner, environment, cost center | Soft-mandatory or hard depending on rule |
| Instance size | Do not use instance types outside the allowed list | Soft/hard depending on environment |
| Cost delta | Do not exceed defined cost increase thresholds | Soft/hard per budget |
| Naming | Comply with organizational naming conventions | Advisory or soft-mandatory |

Rules must clearly articulate the condition, applicable scope, and rationale. Avoid overly broad policies that force teams to override frequently, or vague policies that leave reviewers unsure how to fix violations.

## 11. Placing Cost Estimation Alongside Policy Checks

Cost estimation typically requires data from the plan because the number and types of resources after the change reveal the expected cost increase. Consequently, cost checks fit right after plan and before approval, alongside policy evaluation.

Conditions that can be evaluated include:

- Estimated monthly cost of the environment after the change.
- Delta compared to current cost or baseline.
- New high-cost resources or resources outside the approved catalog.
- Instance counts, database classes, disk sizes, or data transfer.
- Cost levels exceeding thresholds by environment, team, or cost center.

A cost estimate is a forecast based on catalogs, regions, usage assumptions, and plan information. It may not fully reflect discounts, commitments, actual traffic, data transfer, autoscaling, or usage-metered services. Do not treat an estimate as an exact invoice or a replacement for post-deploy budget alerts and cost monitoring.

## 12. Defining Context-Aware Cost Thresholds

Do not use a single cost threshold across all modules and environments. You can categorize them:

| Scope | Control Example |
|---|---|
| Development | Limit instance types and resource counts |
| Staging | Limit total cost and lifetime |
| Production | Cost increase threshold requiring service owner/finance review |
| Shared platform | Budget by cost center or team |
| Data platform | Check storage growth, retention, and data transfer |

Thresholds need an owner and a review period. When a workload grows legitimately, budget or threshold changes must be approved and version-controlled alongside policies.

## 13. Handling Sequence When Policies Fail

If a mandatory policy check fails, the pipeline should stop before approval/apply. Contributors should receive:

1. The violated policy and rule name.
2. The affected resource address or group of resources.
3. The violating value/condition at a level that does not expose secrets.
4. Why the rule exists and its severity.
5. Guidance on fixing the configuration or how to request an exception.

After fixing HCL or inputs, generate a new plan and re-run policies on the new plan. Do not just re-run policies against old JSON if the source or state has changed.

## 14. Policy Results Must Be Published Before Approval

An approval request should provide enough information for reviewers to evaluate:

- Plan summary: create, update, delete, and replacement.
- Results of each policy set, rule, and enforcement level.
- Advisory and soft-mandatory warnings.
- Blocking hard-mandatory violations.
- Cost estimate, cost delta, and calculation assumptions.
- Commit SHA, environment, workspace/backend, and plan artifact ID.
- Related test, validation, and security scan results.
- Active exceptions, owners, and expiration dates.

Do not force reviewers to dig through raw logs to find policy failures. Pipelines should generate readable reports, link to protected details, and preserve evidence for audits.

## 15. Approval Opens Only After the Policy Gate Passes

Conditions to open the approval gate may include:

- Mandatory static checks succeeded.
- The plan was generated in the correct environment.
- Mandatory policies have no violations.
- Cost estimate was generated and is within threshold or has a valid exception.
- Mandatory tests and security scans passed.
- Plan artifact and metadata are securely stored.

If a hard-mandatory policy fails, do not allow reviewers to click Approve to bypass it. If the organization has an emergency exception process, it must be a separate flow with explicit permissions, justification, expiration, and audit records.

## 16. Applying the Exact Checked Plan

After approval, the apply job must retrieve the exact saved plan artifact evaluated by the policy engine:

~~~bash
terraform apply -input=false tfplan
~~~

Do not run `terraform apply` without a plan file after approval if the goal is to apply the exact reviewed plan; doing so can generate a new plan. If state changed and made the saved plan stale, stop the apply, generate a new plan, re-run policies, and require new approval.

Bind the artifact to commit SHA, environment, backend/workspace, Terraform version, and checksum. The apply job should verify this metadata before using it. Do not reuse plan artifacts across development, staging, and production.

## 17. Handling Exceptions and Overrides

Some changes may require temporary exceptions—such as opening ingress during a migration or scaling up a database during an incident. An exception needs:

- The policy/rule requested for exemption.
- Specific resource and environment.
- Business justification and impact if not executed.
- Risk mitigation measures.
- Accountable person and independent approver.
- Start time and expiration time.
- Evidence that the configuration was restored after the exception expires.

Do not write long-lived wildcard exceptions or disable an entire policy set to handle a single resource. Limit exception scope and duration; upon expiration, the policy must resume normal enforcement.

## 18. Policy Testing and Policy Version Management

Policies are code and need testing:

- Unit tests for rules using valid and invalid plan data.
- Tests for unknown, null, missing attributes, and out-of-scope resources.
- Tests covering action lists with create, update, delete, and replacement.
- Tests for valid, expired, and out-of-scope exceptions.
- Regression tests before upgrading policy engine or provider versions.
- Independent review when rule changes could cause pipelines to block broadly.

Manage policies in version control, attach the policy version or commit to reports, and store policy results per pipeline run. When a policy changes after a plan was created, re-evaluate the plan against the current policy version before approval.

## 19. Avoiding False Positives and Overly Strict Policies

Overly broad or context-unaware policies can block valid changes. For example, a public security group may be necessary for a public load balancer but disallowed for a database; rules need to consider resource type, port, protocol, and workload role.

To reduce false positives:

- Distinguish production from non-production.
- Classify resources by module, service, or data sensitivity.
- Handle unknown values cautiously with clear messages.
- Allow narrowly scoped, time-bound exceptions.
- Track violation and override rates to refine rules.
- Pilot policies in advisory mode before moving to mandatory where appropriate.

Do not lower the enforcement level simply because a policy is noisy. Determine whether the rule is flawed, plan data is missing, or exceptions are poorly designed.

## 20. Handling Unknown Values in Plans

Some attributes only get values after apply, or the provider returns them only after creating the resource. Policy engines must distinguish:

- Values that are known and violating.
- Values that are known and compliant.
- Values that are unknown at plan time.
- Attributes absent from the schema or inapplicable to the resource.

Never treat unknown as a safe value. For critical security attributes such as encryption or public access, you may require explicit configuration or block the plan if compliance cannot be proven. For lower-risk attributes, you may surface a warning for reviewers to assess.

Rules should avoid assuming that missing/null means false or that a resource does not exist. Read the plan JSON schema and check how the provider represents values before writing policies.

## 21. Permissions and Protecting Policy Input Data

Plan JSON, cost estimates, and policy reports can contain resource addresses, account IDs, network topology, inputs, and sensitive attributes. Therefore:

- Policy runners only accept artifacts from trusted pipelines.
- Restrict plan artifact read access by repository/environment.
- Do not print the entire plan JSON to console logs.
- Do not grant cloud apply credentials to policy runners if they only analyze data.
- Use separate identities for plan, policy, and apply when the platform supports it.
- Encrypt artifacts and set appropriate retention.
- Record audits of policy version, input artifact, and evaluation results.

Policy engines generally do not need permission to modify cloud resources. Separating this permission limits blast radius if the policy job or its dependencies are compromised.

## 22. Example Pipeline with a Policy Gate

The example below illustrates a general flow; job names and syntax must be adapted to the CI platform:

~~~yaml
stages:
  - validate
  - plan
  - policy
  - approve
  - apply

validate:
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false -lockfile=readonly
    - terraform validate

plan:
  script:
    - terraform init -input=false -lockfile=readonly
    - terraform plan -input=false -out=tfplan
    - terraform show -json tfplan > tfplan.json
  artifacts:
    paths:
      - tfplan
      - tfplan.json

policy:
  needs:
    - plan
  script:
    - conftest test tfplan.json --policy policy/
    - ./cost-check tfplan.json

approve:
  when: manual
  needs:
    - policy

apply:
  needs:
    - plan
    - approve
  script:
    - terraform apply -input=false tfplan
~~~

This is pseudoconfiguration. A real pipeline must guarantee that artifacts from the plan job are passed intact to policy and apply; the apply job must depend on both policy success and approval. Artifacts must be tied to commit, environment, and run ID, and protected because they may contain secrets.

If policy fails, the approve job must not open. If the plan artifact changes, source changes, or the plan becomes stale, the plan must be regenerated, policies re-run, and a new approval obtained.

## 23. Common Mistakes When Placing Policy Checks

| Symptom | Cause | Fix |
|---|---|---|
| Policy runs only after apply | Pipeline places the gate too late | Move plan-aware checks before approval/apply |
| Policy reads HCL and misses replacement | Uses only static scans | Evaluate saved plan/JSON plan |
| Policy and apply use two different plans | Generates separate plans for policy and apply | Share the same saved artifact |
| Approval still opens when hard policy fails | Incorrect job dependencies | Require the policy job to succeed before approval |
| Cost check misses actual costs | Estimate lacks usage/discounts/data transfer | Display assumptions and add cost monitoring |
| Unknown treated as passing | Rule handles missing/null unclearly | Define unknown behavior based on risk |
| Overrides lack audit | Exceptions managed out-of-band | Require owner, justification, expiry, and approval |
| Policy runner holds cloud apply permissions | Shared credentials across jobs | Separate identities and use least privilege |
| Report leaks data | Logs full plan JSON | Restrict artifacts and filter reports |

## 24. Policy Gate Placement Review Checklist

Before putting a pipeline into use:

- [ ] Static checks run before plan.
- [ ] Plan is generated from the exact commit and environment.
- [ ] Policy-aware checks run after plan.
- [ ] Policy engine reads the exact saved plan artifact used for apply.
- [ ] Cost estimate and thresholds are evaluated before approval.
- [ ] Hard-mandatory violations block approval/apply.
- [ ] Advisory/soft-mandatory have owners and an override process.
- [ ] Policy results and cost reports are visible to reviewers.
- [ ] Unknown/null are handled according to risk level.
- [ ] Apply job depends on policy pass and valid approval.
- [ ] Stale plans or source changes invalidate approval.
- [ ] Artifacts, reports, and audit logs are protected.

## 25. Best Practices

Run configuration checks early for fast feedback, but place plan-based policy checks and cost estimation after generating the saved plan and before opening the approval gate. Evaluate the exact same artifact that the apply job will use; if the plan or source changes, re-run policies and request new approval.

Classify policies by enforcement severity, explain violations clearly, restrict override permissions, and preserve audit records. Protect plan JSON and reports, handle unknown values intentionally, test policies as code, and combine cost estimates with budget monitoring to manage expenses.

When the policy gate sits in the right place, the pipeline prevents violating changes before deployment, helps reviewers make evidence-based decisions, and keeps apply bound to a checked and approved plan.
