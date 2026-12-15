# Infrastructure as Code Policy: Managing Authorization Policies Through Source Code

## 1. What Is an Infrastructure as Code Policy?

In cloud environments, access permissions are often configured alongside infrastructure: IAM roles, service accounts, trust relationships, resource policies, database grants, network policies, secret access, buckets, and queues. If these permissions are created manually in a console, it becomes very difficult to know which configuration is running, who changed what, how environments differ, and how to reproduce the setup accurately after an incident.

**Infrastructure as Code (IaC)** describes desired infrastructure in files managed under version control. **Infrastructure as Code policy** refers to the rules governing how infrastructure is declared and changed via code: who may create/modify which resources, which IAM configurations are acceptable, which permissions are overly broad, how tenant boundaries are protected, and which changes require approval before deployment.

Within this topic, two related layers must be distinguished:

- **Policies governing IaC (deployment guardrails):** evaluate Terraform plans, Kubernetes manifests, or cloud configs prior to deployment. For example: reject IAM policies with `Action: "*"`, public buckets, or role trusts allowing all principals.
- **Authorization policies running in application/cloud runtime:** decide whether a subject may perform an action on a resource in a given context. For example: whether a user has `document:read` on a document in the current tenant.

These two layers complement each other. Guardrails can stop an overly broad IAM role from deploying, yet **do not replace** API checks on individual objects/tenants. Conversely, sound application policies cannot protect secrets or buckets if Cloud IAM grants read access to an unintended workload.

The **SECURITY_AUTHORIZATION_FUNDAMENTALS** module focuses on decisions by **subject, action, resource, and context**, practicing RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing. IaC embeds these principles into the workflow that provisions infrastructure, identities, and workload permissions so they can be reviewed, tested, and reproduced.

## 2. Authorization Policies Declared via IaC

| Component | Common Permission Config | Risk if Declared Too Broadly |
|---|---|---|
| Identity policy | Permissions attached to IAM users/roles/service accounts | Workload can read, alter, or delete out-of-scope resources. |
| Trust policy / workload identity | Who can assume a role or impersonate a service account | External principals or other workloads hijack privileged identities. |
| Resource-based policy | Who can access buckets, queues, keys, secrets, or service endpoints | Resources accidentally become public or accessible cross-tenant. |
| Organization/account guardrail | Maximum permission ceiling in an account/project/subscription | An account or environment exceeds organizational security baselines. |
| Database grants / row security | Schema/table/row permissions, tenant context | Services read or edit data beyond assigned scope. |
| Kubernetes RBAC | `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding` permissions | Service accounts can read Secrets, create privileged workloads, or administer the cluster. |
| Secret access | Who can read secrets, keys, certificates, and sensitive config parameters | Credentials leak to unrelated workloads or tenants. |
| Network policy | Which workloads may call which endpoints/services | Overly broad internal paths enable lateral movement or confused deputies. |

One workload may hold multiple identities simultaneously: a cloud IAM role, a Kubernetes service account, a database principal, and an internal service-calling identity. Threat models must document **which identity is used at each trust boundary**, rather than loosely calling everything "the service account."

## 3. Principles for Designing Policies in IaC

### 3.1. Least Privilege and Deny by Default

Grant only genuinely required actions, resources, and conditions. A report-reading worker should not receive `s3:*` across an entire bucket; an API that only reads config secrets should not have permission to delete secrets or edit policies. Without an explicit grant rule, access is denied by default.

Suspicious patterns requiring careful review:

```json
{
  "Effect": "Allow",
  "Action": "*",
  "Resource": "*"
}
```

Or a trust policy permitting all principals from an overly broad scope. Wildcards are not always syntactically invalid, yet `*` permissions must be reviewed for **effective semantics, resources, conditions, and escalation potential**. Do not merely grep for `"*"` and conclude every policy is dangerous; some actions require resource wildcards per cloud provider specifications and need controlled exception guardrails.

### 3.2. Separate Human and Workload Identities

Logged-in users and background services are two distinct subject types. Never embed long-lived user access keys in Terraform variables or container environments. Workloads should use platform-issued short-lived identity mechanisms; workload permissions must be strictly sufficient for technical duties.

When a service acts on a user's behalf, it must preserve **requester/actor context** and verify the requester's permissions on the action/resource. A worker's IAM permissions must never automatically become the end user's business permissions; this prevents confused deputy attacks.

### 3.3. Preserve Tenant Boundaries at Every Layer

Tenants can be isolated via accounts/projects/subscriptions, roles, resource namespaces, database row policies, or combinations thereof. When sharing resources, policies must bind verified tenants to resource tenants. Tags like `tenant_id` are trustworthy only if tag assignment and modification workflows are controlled; if a workload can change its own tags to gain permissions, tag conditions become an escalation path.

### 3.4. Separate Deployment Permissions from Runtime Permissions

CI/CD needs permissions to create or update infrastructure within defined bounds. Production applications should hold only necessary runtime permissions, not `iam:CreatePolicy`, `iam:AttachRolePolicy`, or cluster-admin rights without clear justification. Use dedicated deployment identities, short-lived credentials, and separate dev/staging/prod environments.

### 3.5. Reviewable, Testable, and Reproducible

Policies must live in version control with owners, change history, tests, approvals, and deployment artifacts. Avoid editing directly in consoles and letting IaC drift from live state. Released policies should carry a version/hash or release commit for auditing decisions and infrastructure changes.

## 4. Policy-as-Code Management Workflow

```mermaid
flowchart TD
  A[Developer edits IaC / IAM policy] --> B[Pull request + review]
  B --> C[Format, schema, validate]
  C --> D[Generate plan / rendered manifests]
  D --> E[Policy-as-code checks]
  E --> F{Violations found?}
  F -->|Yes| G[Block + report rule and resource]
  F -->|No| H[Security review / approval by risk]
  H --> I[Apply with scoped deployment identity]
  I --> J[Cloud state / runtime resources]
  J --> K[Drift detection + inventory]
  K --> L[Audit, alert, remediation]
```

A typical pipeline includes these steps:

1. **Format and validate:** check IaC syntax, module/provider versions, schemas, and references.
2. **Plan/render:** generate Terraform JSON plans or rendered manifests to evaluate what is actually slated for deployment.
3. **Policy checks:** check wildcards, trust principals, public access, tenant scopes, encryption, logging, and admin permissions.
4. **Policy testing:** positive/negative tests for allowed cases, denied cases, missing conditions, and exceptions.
5. **Review:** authorized reviewers inspect diffs, permission impacts, and exceptions; privilege-expanding changes require higher approval levels.
6. **Apply:** CI uses a dedicated deployment identity, running only from trusted branches/workflows and approved environment scopes.
7. **Verify and drift detection:** inspect cloud state post-apply, catching console edits or unmanaged out-of-band resources.
8. **Audit/remediation:** record who changed what, which policy version applied, which plan was approved, and execution outcomes.

Never run `apply` simply because policy checks passed. Verify the plan matches the reviewed commit, did not mutate between plan and apply, and pipeline credentials cannot be invoked by workflows from untrusted forks or pull requests.

## 5. Terraform Example: IAM Policy with Narrow Resource Scope

Suppose `report-reader` only needs to read objects under `tenant-a`'s prefix in a reports bucket. The example below is an **illustrative AWS IAM identity policy**; substitute real bucket names, ARNs, providers, and environment rules.

```hcl
resource "aws_iam_policy" "tenant_a_report_reader" {
  name        = "tenant-a-report-reader"
  description = "Read report objects for tenant A only"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "ReadTenantAReports"
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = ["arn:aws:s3:::company-reports/tenant-a/*"]
    }]
  })
}

resource "aws_iam_role_policy_attachment" "report_reader" {
  role       = aws_iam_role.report_reader.name
  policy_arn = aws_iam_policy.tenant_a_report_reader.arn
}
```

Key takeaways:

- Action is only `s3:GetObject`; no `PutObject`, `DeleteObject`, or full `s3:*`.
- Resource is scoped to prefix `tenant-a/*`; not the whole bucket or all buckets.
- Dedicated runtime role for `report_reader`; do not attach this policy to infrastructure deployment roles.
- If the app needs `ListBucket`, that usually requires a separate statement on the bucket ARN with an appropriate `s3:prefix` condition; never widen object `Resource` to a system-wide wildcard just to "make it work."

**Limitations:** An IAM policy is only one part of AWS's effective decision. Outcomes also depend on identity policies, resource policies, permissions boundaries, session policies, SCPs/RCPs (where applicable), trust policies, and explicit denies. Verify semantics for the specific principal type and AWS service in use; never assume a single `Allow` statement guarantees the final request succeeds.

### Trust Policies Must Restrict Who Can Assume Roles

A report-reading role needs a trust relationship limiting which workloads may assume it. Avoid wildcard principals or uncontrolled trust conditions. In Kubernetes using IAM Roles for Service Accounts (IRSA), trust policies typically bind the OIDC provider, audience, and subject claim matching the exact namespace/service account. On other platforms, apply equivalent workload-identity mechanisms.

Never place private keys, long-lived access keys, or secrets in `.tf` files, plan outputs, plaintext variables, or repositories. Terraform state can hold sensitive data even when attributes are marked `sensitive`; protect remote backends with encryption, access control, locking, and appropriate retention.

## 6. Policy-as-Code Checking Terraform Plans with OPA/Rego

Beyond declaring IAM in Terraform, a policy engine can inspect **rendered plans** before apply. The following example uses **Rego v1** syntax and assumes Terraform plan JSON contains `aws_iam_policy` resources with `change.after.policy` as a JSON string known at plan time.

```rego
package terraform.authz

import rego.v1

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_iam_policy"
    after := rc.change.after
    is_string(after.policy)
    policy_doc := json.unmarshal(after.policy)
    some statement in policy_doc.Statement
    statement.Effect == "Allow"
    statement.Action == "*"
    msg := sprintf("IAM policy %s grants wildcard Action", [rc.address])
}

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_iam_policy"
    after := rc.change.after
    is_string(after.policy)
    policy_doc := json.unmarshal(after.policy)
    some statement in policy_doc.Statement
    statement.Effect == "Allow"
    statement.Resource == "*"
    msg := sprintf("IAM policy %s grants wildcard Resource", [rc.address])
}
```

This is an **illustrative guardrail**, not a comprehensive IAM checker. Policy structures can use `Action`/`Resource` as arrays, include `NotAction`, `NotResource`, conditions, multiple policy resource types, or plan-time unknown values. Production rules must normalize data and inspect equivalent forms rather than matching only the literal string `"*"`. Some legitimate cloud actions require resource wildcards, which must be handled via justified, reviewer-approved exception allowlists.

Terraform plan JSON can mark unknown values in `change.after_unknown`. For undetermined sensitive permission fields, pipelines should **fail closed or require complete plans/manual review** per organizational policy; never treat "no wildcard seen" as proof of safety.

Policy tests can run in pipelines using OPA/Conftest. Illustrative commands when the repository already configures inputs and the policy directory:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
conftest test tfplan.json --policy policy/
```

These commands are merely a workflow template. Protect `tfplan` and `tfplan.json` since plans can hold sensitive values; never upload them as public artifacts or print full plans into CI logs. Production pipelines must pin Terraform/provider/OPA/Conftest versions and apply the exact plan reviewed for the commit.

## 7. Enforcing Tenant Controls Across Cloud IAM and Applications

Tenant isolation should be protected across multiple clearly defined layers:

| Layer | Application Method | What to Verify |
|---|---|---|
| Account/project/subscription | Isolate workloads or data by tenant when appropriate | Cross-account/project trust, billing/admin access, and support paths. |
| Workload identity | Separate role/service account or verified claims/tags | Tenant A workload cannot assume tenant B identity. |
| Resource ARN/name | Scope resources/prefixes by tenant | Clients cannot pick out-of-scope ARNs/prefixes. |
| Resource tag/attribute | ABAC via tenant tag or owner | Only controlled identities can create/edit tags used in permission conditions. |
| Database row policy | Enforce server-side `tenant_id` in queries/RLS | Connection pools reset context; DB roles cannot unintentionally bypass policies. |
| Application authorization | Check subject/action/resource/context at PEP/PDP | BOLA/IDOR cannot access cross-tenant via API/search/export. |

For example, tag-based ABAC may compare `principal.tenant` with `resource.tenant`. Yet if a workload can attach `tenant=A` to a resource itself and rely on that tag for access, it can grant itself access. Manage **tag assignment/editing permissions** separately, verify tag provenance, and audit tag mutations. For sensitive resources, stronger account or resource boundaries may be required beyond tag conditions alone.

For Kubernetes, a namespaced `RoleBinding` has narrower scope than a `ClusterRoleBinding`; granting cluster-wide `get/list/watch secrets` to a service account carries massive impact. Policy-as-code should inspect subjects, verbs, `apiGroups`, resources, and namespaces, and flag permissions to create privileged pods, mount `hostPath`, or impersonate service accounts that could enable escalation.

## 8. Exceptions and Break-Glass Access

Not all broad permissions can be eliminated entirely: backups, incident response, migrations, or data recovery sometimes require temporarily elevated access. Exceptions must be modeled as a **controlled special-grant path**, not inline comments silencing scanner rules.

A sound exception includes:

- **Owner and justification:** who is accountable, and which use case requires the permission.
- **Scope:** exact actions, resources, tenants, accounts, and environments.
- **Expiration:** automatic expiry or scheduled review; never permanent if meant only for incidents.
- **Approval:** separate requester and approver for sensitive permissions.
- **Auditing:** record activation time, caller, resource, action, ticket/incident, and revocation time.
- **Testing:** policy checks proving the exception allows only the intended case while out-of-scope cases remain denied.

Never store break-glass secrets or tokens in an IaC repo. Emergency credential issuance workflows must be separately protected, rotated, and monitored.

## 9. Drift Detection and Managing Out-of-Band Changes

IaC describes desired state, yet cloud resources can be altered via console, CLI, other APIs, or out-of-band automation. **Configuration drift** occurs when live state diverges from code/state definitions. In IAM, drift can create unreviewed permissions or silently drop a deny/condition.

A control workflow should:

1. Run scheduled plan/drift detection and trigger runs after privileged changes.
2. Compare cloud inventory against the source of truth; distinguish intentional changes, service-managed updates, and out-of-process changes.
3. Alert when unlisted policies/roles/trusts/resource policies appear or privileges expand anomalously.
4. Assess impact before auto-reverting; some incident changes preserve forensic evidence prior to remediation.
5. Reconcile approved changes back into IaC rather than letting the console become an uncontrolled second source of truth.
6. Audit actor, timestamp, resource, policy diff, and ticket/approval.

Do not blindly auto-`apply` to fix every drift without impact assessment: doing so can disrupt workloads or wipe emergency investigation configs. For high-risk permissions, block out-of-pipeline edits or require extra verification.

## 10. Protecting the Pipeline and Terraform State

Policy-as-code is only as trustworthy as **the policy deployment path**. If users can alter CI workflows, tamper with policy tests, swap module sources, or abuse apply credentials, every guardrail can be bypassed.

- **Protected branches and reviews:** require code-owner/security reviews for IAM, trust policies, organizational guardrails, and privileged roles.
- **Dedicated pipeline identity:** use OIDC federation or short-lived credentials; never share a long-lived admin access key across developers and CI.
- **Plan/apply provenance:** guarantee `apply` executes the exact approved plan, commit, and workspace/environment; guard against races if infrastructure shifts between plan and apply.
- **Never run untrusted code with production privileges:** fork PRs or workflows from untrusted contributors must never receive secrets or deployment tokens.
- **Protect state:** remote backends need encryption, access control, versioning/backups, and locking; state may contain secrets or internal metadata.
- **Pin dependencies:** pin providers/modules/actions and control download sources; review version bumps that may alter generated policies.
- **Auditing:** log who approved/applied, commit, plan digest, environment, policy check outcomes, and cloud API responses.

Terraform's `sensitive = true` primarily hides values from certain UI/log outputs; **it does not encrypt state** and does not make secrets safe if state backend permissions are overly broad. Prefer referencing secrets from a secret manager and strictly limiting state read access.

## 11. Testing Policy-as-Code

Test suites must prove both permitted and denied configurations. Passing "plan ran without syntax errors" is insufficient.

| Case | Expectation |
|---|---|
| Role reads only required bucket/prefix and actions | Pass; scope no broader than task. |
| IAM policy grants `Action: "*"` or unallowlisted resource wildcard | Fail and pinpoint violating resource/rule. |
| Trust policy allows unknown or overly broad principal | Fail or require exception review. |
| Tenant A workload assumes tenant B role/resource | Blocked by trust/ABAC/resource boundary and runtime tests. |
| Runtime role can edit IAM policies/attach admin policies | Fail unless part of approved deployment/admin role. |
| Kubernetes workload gets `cluster-admin` outside special cases | Fail; exceptions require owner, expiry, and approval. |
| Resource policy grants public access | Fail unless resource is classified public with explicit approval. |
| Policy condition relies on workload-editable tag | Fail review or test proving tag-edit permissions are separated. |
| Unknown policy value at plan time | Fail closed or require extra review step per rule. |
| Expired break-glass exception | No longer active; alert if still present. |
| Drift introduces extra permissions outside IaC | Alert with verification/remediation workflow and audit. |
| IaC policy check bypassed in workflow | Pipeline protection blocks apply; test workflow permissions. |
| App-level policy lets user read another tenant's object | Runtime authorization test must deny even if Cloud IAM lets service read DB. |

### Policy Unit Tests vs. Cloud Integration Tests

**Policy-as-code unit tests** run against known plan/manifest fixtures to validate rules. **Integration tests** verify real identities in a sandbox: does the role assume properly for the right workload, does the service read only target resources, do DB/RLS enforce tenant scopes? **Runtime application tests** call APIs with distinct principals/tenants to confirm BOLA/BFLA are blocked. Never substitute Rego unit tests for cloud-provider permission tests because policy engine semantics, identity federation, and service APIs depend on the live environment.

### Guardrail Test Case Examples

```text
Case A — least privilege:
  Action = [s3:GetObject]
  Resource = company-reports/tenant-a/*
  Expected = PASS

Case B — wildcard escalation:
  Action = *
  Resource = *
  Expected = DENY

Case C — cross-tenant:
  Principal tenant = A
  Resource tenant = B
  Expected = DENY

Case D — unknown plan value:
  IAM policy not fully known at plan time
  Expected = BLOCK or manual approval; never assume PASS
```

## 12. Observability and Auditing Infrastructure Permissions

When a request is denied or a role changes, you must trace **IaC commit → policy check → approval → deployment → cloud change → runtime decision**. Useful records include:

- Resource/role/policy ID and account/project/cluster/tenant scope.
- Commit SHA, module/provider versions, policy-as-code bundle version/hash.
- Plan/apply identity, reviewer/approver, workflow run, and timestamp.
- Policy check rule ID, outcome, exception/expiry if applicable.
- Corresponding cloud audit event or Kubernetes audit record.
- Authorization decision at the application PEP/PDP when the permission is exercised.

Never log secrets, private keys, access tokens, or entire state files. Restrict log and state read access by role, tenant, and investigation purpose. Audit logs are themselves assets requiring authorization; someone permitted to deploy infrastructure does not automatically get permission to edit or delete audit evidence.

Metrics to track: policy violations by severity, active exceptions, new IAM wildcards, out-of-pipeline drift, roles with expanded privileges, anomalous role assumptions, and runtime authorization `DENY`/`ERROR` rates after deployments. Avoid high-cardinality personal/resource IDs as metric labels.

## 13. Practice Exercise: Reviewing an IAM Change in Terraform

A pull request adds permissions for `invoice-worker`:

```hcl
resource "aws_iam_policy" "invoice_worker" {
  name = "invoice-worker-policy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
      Resource = "arn:aws:s3:::company-data/*"
    }]
  })
}
```

The worker only needs to read reconciliation files in `tenant-A/invoices/`. **Identify the issues, propose a narrower policy, and list the tests to run.**

**Suggested solution:** The policy grants read, write, and delete across all prefixes of bucket `company-data`, far broader than the task. Grant only `s3:GetObject` on `arn:aws:s3:::company-data/tenant-a/invoices/*`; if listing is needed, add `s3:ListBucket` separately on the bucket ARN with an appropriate prefix condition. Verify the trust policy lets only the intended workload assume the role, tag-edit permissions prevent self-reassigning tenants, CI policy checks flag wildcards, and integration tests confirm tenant A reads the exact prefix while tenant B and write/delete operations are denied. Also verify other policies or resource policies do not inadvertently widen effective permissions.

## 14. Production Readiness Checklist for IaC Policies

1. **Identity and resource inventory:** identify users, workloads, roles, service accounts, resources, actions, tenants, and trust relationships.
2. **Least privilege:** avoid action/resource wildcards without approved justification and exceptions; separate deploy and runtime permissions.
3. **Tenant boundaries:** bind accounts/projects, roles, resource ARNs/tags, DBs, and application authorization; protect tenant/tag data sources.
4. **Policy-as-code in CI:** validate/render plans, evaluate rules, fail closed on unknown permission values, and review privileged changes.
5. **Secure pipelines/state:** short-lived credentials, protected workflows, plan provenance, encrypted and access-restricted state backends.
6. **Versioning and lifecycle:** artifacts carry history, approvals, and hashes/versions; exceptions have owners/expiries; rollbacks are assessed for permission impact.
7. **Drift and runtime:** detect out-of-IaC edits, audit cloud events, test APIs/workers, and ensure PEP/PDP enforce policies properly.
8. **Measurement and investigation:** monitor privilege expansion, policy violations, drift, unusual assume-role calls, and runtime `DENY`/`ERROR`.

**Infrastructure as code policy** turns cloud permission configurations into reviewable, testable, approvable, and reproducible changes. Pipeline guardrails prevent overly broad infrastructure permissions before deployment; runtime RBAC/ABAC, object, and tenant checks continue protecting data while workloads operate. Both layers must align with **least privilege, default deny, and server-side enforcement** to prevent a convenient infrastructure setup from turning into a privilege escalation path.
