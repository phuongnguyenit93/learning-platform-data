# Distinguishing Advisory Warnings from Blocking Gates

Policy-as-Code helps check infrastructure configurations against organizational regulations before changes are applied. However, not every finding requires stopping the pipeline. A warning can highlight an item needing review or improvement; a blocking gate must stop a change from proceeding when it violates a mandatory requirement.

If every warning is turned into a blocking failure, the pipeline will generate excessive false positives, slow down changes, and push teams to look for ways to bypass controls. If even severe violations only produce warnings, dangerous configurations can still be deployed. Therefore, findings must be categorized by risk level, mandatoriness, environment, and remediation feasibility, while clearly specifying who is authorized to approve exceptions.

## 1. Distinguishing Warnings from Blocking Gates

The two result types serve different purposes:

- **Advisory warning:** flags an issue that should be reviewed. The pipeline can still proceed if all other mandatory conditions pass. Warnings must include a reason, a recommendation, and a place to track them so they are not forgotten.
- **Blocking gate:** fails evaluation and prevents the pipeline from advancing to the next apply, deploy, or release step. It can only be bypassed through an exception with clear authority, scope, and expiration if policy permits.

Examples:

| Finding | Typically Appropriate Handling | Reason |
|---|---|---|
| Dev resource missing responsible team tag | Warning | Useful for governance but usually creates no direct system safety risk |
| Dev instance larger than recommended size | Warning or cost confirmation required | Need to check test load and budget before blocking |
| Resource name does not follow convention | Warning during transition; can block new resources after standardization | Can affect search, automation, and governance |
| Production database lacks required encryption | Block | Violates data protection requirements |
| Production storage public outside policy | Block | Risks data exposure |
| IAM role granted broad administrative permissions out of scope | Block | Can create a privilege escalation path |
| Production plan intends to delete a database containing data | Block or require special approval | Risks data loss and major outage |

Classification depends on organizational policy. A missing tag can be a blocking condition if tags are used as the basis for authorization or automated resource deletion. Conversely, a security finding may need further evaluation if the policy lacks enough data to conclude. Actual impact must be assessed rather than relying solely on rule names.

## 2. Severity and Enforcement Are Distinct Concepts

Severity describes the potential impact of a finding. Enforcement describes how the pipeline responds. These two attributes are related but not identical.

| Severity | Reference Meaning | Possible Enforcement |
|---|---|---|
| Critical | Severe risk, e.g., public exposure of sensitive data or uncontrolled admin privileges | Usually block in all environments with real data |
| High | Major risk, though potentially dependent on scope or conditions | Block in staging/production or require approval; sandbox may warn |
| Medium | Deviation needing remediation but with limited impact | Warn, create a ticket, or set a remediation deadline |
| Low/Info | Recommendation, quality, or optimization | Notify and track trends |

Enforcement should not be inferred solely from severity. For instance, a medium finding might block if it violates a mandatory legal requirement; a high finding might be temporarily accepted in an isolated test environment if appropriate compensating controls and approvals are in place.

Each policy should declare at minimum: rule ID, description, severity, enforcement, applicable scope, exemption conditions, remediation guidance, and owner. This helps teams understand why one finding merely warns while another stops the pipeline.

## 3. Choosing Enforcement by Environment and Change Type

Environments differ in trust level and blast radius. The same rule can be rolled out progressively:

| Environment | Common Application |
|---|---|
| Local/dev sandbox | Run as advisory to help developers catch issues early; block only non-negotiable baseline security rules |
| Shared development | Warn on transitioning conventions; block committed secrets, dangerous public access, or out-of-scope permissions |
| Staging | Apply close to production standards to validate before promotion; allow time-bound exceptions when testing requires |
| Production | Block mandatory requirements for data, networking, IAM, encryption, backups, and sensitive destructive actions |

Do not rely solely on an environment name passed in by the caller to decide whether to skip a policy. Pipelines and policy engines must verify the target environment from trusted sources such as protected environments, accounts/projects, backends, or deployment identity claims.

Change types can also warrant different enforcement levels. Creating a new resource, modifying IAM permissions, changing a firewall, and deleting a database carry different risks. Action types in the plan can be used to require additional approvals or block certain actions only in production.

## 4. Designing Clear Evaluation Outcomes

An understandable outcome model can include:

| Outcome | Meaning | Pipeline Behavior |
|---|---|---|
| Pass | No violations detected within the checked policy scope | Allowed to proceed |
| Warn | Issue requiring review but not violating blocking conditions | Proceed and record finding |
| Deny/Block | Violates a mandatory policy | Stop before apply/deploy |
| Error/Unknown | Cannot evaluate reliably due to tool failure or missing data | Handle per defined fail-open/fail-closed policy |

This is a workflow-level outcome model; individual tools like OPA, Sentinel, Checkov, or CI platforms may use different status names and exit codes. Pipeline adapters must translate tool results into consistent behavior rather than assuming every tool shares the same exit codes.

In particular, `Error/Unknown` is not the same as `Pass`. If the policy engine fails to run, plan data cannot be parsed, or a critical field is unknown, the pipeline has no evidence to conclude the configuration is safe.

## 5. Deciding Between Fail-Open and Fail-Closed

When a policy engine cannot evaluate, the pipeline needs an explicit rule:

- **Fail-closed:** disallow sensitive steps from proceeding if the policy cannot be evaluated. Appropriate for mandatory controls on data, IAM, network exposure, or production apply.
- **Fail-open:** allow proceeding while logging the check failure and alerting. Appropriate only for advisory checks or certain controls that have approved fallback mechanisms.

Do not set a single mode for all policies. For example, if a tag reporting service is disrupted, a dev deployment might proceed while logging a warning. If the policy checking public access on a production bucket fails to run, the pipeline should stop because there is no evidence of data protection.

Fail-open/fail-closed rules must cover connection errors, plan parsing errors, policy bundle load failures, timeouts, and unknown values. Technical errors must not be converted into a pass status just to keep pipelines green.

## 6. Placing Policies at the Right Points in the IaC Workflow

Policies can be checked across multiple stages, with each stage seeing a different slice of the system:

1. **Source check:** inspects source code before merge, e.g., detecting secrets, public access configurations, or unapproved modules.
2. **Static configuration check:** inspects HCL, YAML, manifests, and configurations before calling providers.
3. **Plan check:** analyzes actions and projected values in the Terraform plan to evaluate actual impact.
4. **Apply/deploy gate:** confirms approvals, policy status, and environment conditions right before execution.
5. **Runtime compliance:** inspects running resources to detect drift or post-deployment violations.

Source checks can catch obvious misconfigurations, though they cannot always know final values after modules, variables, and providers are evaluated. Plan checks have better context on actions and projected attributes, though they may contain unknown or sensitive values. Runtime scans see actual state, though they detect issues after changes have already occurred.

Therefore, critical controls should be placed at multiple complementary points. For example, detect secrets at source, block public storage in the plan, and continue monitoring public access at runtime.

## 7. Example: Warning on Tags and Blocking Public Storage

Suppose an organization has two rules:

- Every resource should have an `owner` tag to support governance. Missing the tag is a warning during the rollout phase.
- Storage holding production data must not be public. Violation is a deny.

Policy results can be standardized at the pipeline layer as follows:

```json
{
  "findings": [
    {
      "policy_id": "TAG-001",
      "severity": "low",
      "enforcement": "warn",
      "resource": "module.app.aws_instance.web",
      "message": "Missing owner tag",
      "remediation": "Add the owner tag in the module or root module"
    },
    {
      "policy_id": "DATA-004",
      "severity": "critical",
      "enforcement": "block",
      "resource": "aws_s3_bucket_public_access_block.data",
      "message": "Projected configuration allows public access in production",
      "remediation": "Enable public access blocks and review the bucket policy"
    }
  ]
}
```

This is an illustrative schema an organization can define itself, not the native output of a specific policy engine. The pipeline will record warning `TAG-001`, but stop apply because `DATA-004` is a blocking condition. Reports must clearly state which finding caused the pipeline to fail so the person fixing it does not have to guess.

## 8. Organizing Policies in OPA/Rego and Checking Tools

Tools like Open Policy Agent (OPA), Conftest, HashiCorp Sentinel, and IaC scanners can enforce rules in different ways. One policy layer can evaluate configuration data or Terraform plans, and the pipeline then decides whether to warn or block.

Illustrative Rego example for a deny rule when a plan opens public SSH:

```rego
package terraform.guardrails

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_security_group"
  after := resource.change.after
  rule := after.ingress[_]
  rule.from_port <= 22
  rule.to_port >= 22
  rule.cidr_blocks[_] == "0.0.0.0/0"
  msg := sprintf("%s opens SSH from all IPv4 addresses", [resource.address])
}
```

The example assumes the input is Terraform plan JSON and the resource's ingress schema matches what the policy expects. Real data from the active provider version must be inspected; nested blocks, `null` values, unknown values, and other CIDR forms may require additional handling. Production policies need testing with pass/fail/unknown fixtures before enabling enforcement.

For advisory rules, you can create a separate `warn` set or have a pipeline adapter classify findings by policy ID. Avoid using only a `deny` set and downgrading all errors to warnings, as that blurs control boundaries.

## 9. Avoiding False Positives and Reducing Alert Fatigue

False positives occur when a tool reports a violation even though real context shows the change is valid or the rule does not apply. Persistent noisy alerts cause users to ignore even critical warnings.

Ways to reduce false positives:

- Write specific scope descriptions and applicability conditions; avoid vague rules.
- Use normalized plan data and properly handle missing, `null`, or unknown fields.
- Distinguish production resources from sandboxes using trustworthy environment metadata.
- Test policies on sample plans representative of resource types and module variants.
- Have a per-resource/per-policy suppression mechanism with reason, owner, and expiration date.
- Track confirmed finding rates, exceptions, and recurring warnings.
- Fix the policy if the same false positive appears frequently, instead of asking every team to ignore it.

Avoid wildcard suppressions like “skip entire module” or “skip all resources for this team” without limits. The broader the exception, the easier it hides real violations.

## 10. Managing Exceptions Under Control

Some changes need to proceed even if they do not fully satisfy policy, such as time-bound migrations, legacy systems not yet supporting newer encryption, or testing a service in an isolated environment. Exceptions must be managed as risk decisions, not as ways to permanently turn off policies.

An exception request should record:

- Policy ID and specific exempted finding.
- Resource, module, environment, and exception scope.
- Business justification and impact if the change is not made.
- Compensating controls during the exception period.
- Requester, approver, and responsible team.
- Start date, expiration date, and early revocation conditions.
- Associated ticket or evidence.

For example, a legacy resource might be exempted from a new tag requirement for 30 days while awaiting a migration batch. The exception applies only to that resource, has an owner, and has an expiration date. The pipeline should warn before the exception expires and block renewals lacking new approval.

Do not allow pull request authors to self-approve exceptions for their own changes against critical security policies. Approval authority must be separated by risk level.

## 11. CI/CD Workflow Combining Warnings and Blocking Gates

A reference workflow:

```mermaid
flowchart TD
    A[Pull request] --> B[Format, validate, and source scan]
    B --> C[Terraform plan]
    C --> D[Policy evaluation]
    D --> E{Any blocking findings?}
    E -->|Yes| F[Fail pipeline and display remediation]
    E -->|No| G[Display advisory warnings]
    G --> H[Review plan and approval]
    H --> I{Approved?}
    I -->|No| J[Request changes]
    I -->|Yes| K[Apply saved plan]
    K --> L[Runtime compliance scan]
    L --> M[Record evidence and status]
```

The workflow should have the following characteristics:

1. The exact same commit and saved plan are used for policy review and apply, avoiding generating a new plan that differs from the approved one.
2. Blocking findings fail the job with a message containing the policy ID, resource, and remediation steps.
3. Advisory findings are recorded without breaking the successful exit status of mandatory checks.
4. Exceptions must be validated before deciding to skip a finding.
5. If the policy engine errors, the pipeline applies fail-open/fail-closed according to the defined policy type.
6. Policy results are linked with the commit SHA, plan hash, environment, and pipeline run ID.
7. Runtime scans continue detecting drift and violations after apply.

Do not rely solely on a green pipeline status. Reports must distinguish “no violations,” “acceptable warnings present,” and “policy check failed to run.”

## 12. Monitoring Policy Quality and Effectiveness

After rollout, measure whether policies are reducing risk or creating unnecessary friction.

Useful metrics:

- Number of blocking findings by policy, environment, and owning team.
- Number of open advisory warnings and warning age.
- False positive rate and suppression count.
- Number of active, expiring-soon, or overdue exceptions.
- Time from detection to remediation.
- Number of runtime violations recurring after being fixed in the pipeline.
- Rate of pipeline failures caused by policy engine errors rather than real violations.

If a policy constantly generates warnings that nobody fixes, revisit its enforcement level, priority, or messaging. If a policy frequently blocks valid changes, check its scope and fixtures before lowering enforcement. Do not lower enforcement levels merely to reduce pipeline failure counts without evaluating risk.

## 13. Common Enforcement Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Blocking every finding regardless of severity | Many false positives, hard-to-use pipelines | Separate advisory and mandatory policies |
| Only warning even on critical violations | Dangerous infrastructure still gets deployed | Block mandatory security and compliance requirements |
| Equating severity with enforcement | Ignores environment and context | Declare severity and enforcement separately |
| Policy engine errors treated as pass by pipeline | No verification evidence | Define fail-open/fail-closed by risk |
| Skipping all policies when an exception exists | Loss of control over other rules | Scope exceptions to specific policy IDs and resources |
| Exceptions without expiration dates | Temporary bypasses become permanent | Require owner, approver, and expiry |
| Warnings with no assigned owner | Findings remain indefinitely | Assign owner, ticket, and remediation deadline |
| Checking only at source code | Misses final values and actions in plans | Add plan-time and runtime evaluation |
| Not storing evidence | Hard to audit and investigate | Store policy version, result, commit, and approver |

## 14. Checklist Before Enabling Enforcement

- [ ] Each policy has an ID, purpose, scope, owner, and remediation guidance.
- [ ] Severity and enforcement are defined separately.
- [ ] Advisory warnings do not block the pipeline without a mandatory reason.
- [ ] Critical violations are blocked at the appropriate pre-apply/deploy checkpoint.
- [ ] Environment-specific rules rely on trustworthy context.
- [ ] `Error/Unknown` is distinguished from `Pass`.
- [ ] Fail-open/fail-closed behavior is defined by risk level.
- [ ] Policies are tested with pass, fail, null, and unknown data.
- [ ] False positives and suppressions are tracked.
- [ ] Exceptions have scope, justification, approver, and expiration date.
- [ ] Blocking results return clear messages indicating how to remediate.
- [ ] Policy results are linked to commit, plan, environment, and pipeline run.
- [ ] Runtime compliance continues checking after deployment.

Both advisory warnings and blocking gates are necessary in an IaC control system. Warnings help teams improve quality without halting every change; blocking gates protect mandatory requirements before infrastructure is modified. When severity, enforcement, exceptions, and policy engine failure behavior are clearly defined, pipelines maintain delivery speed while preventing unacceptable-risk changes.
