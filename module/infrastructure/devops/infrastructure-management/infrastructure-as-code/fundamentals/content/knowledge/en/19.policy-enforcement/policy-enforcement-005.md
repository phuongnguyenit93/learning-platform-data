# Controlling Publicly Exposed Resources and Overly Permissive Access

An IaC configuration can be syntactically valid and still introduce security risks. For example, a security group might allow the Internet to connect to administrative ports, a bucket might be unintentionally public, or an IAM role might have `*` permissions on all resources. These configurations can be deployed rapidly if pipelines only check formatting and code validity.

Policy as Code helps turn security requirements into rules that can be evaluated automatically on source code or change plans. As a result, teams can detect public resources and overly broad permissions before apply, bring findings into reviews, and block non-compliant changes. Rules must be specific enough to distinguish dangerous configurations from intentionally public, approved cases.

In the `DEVOPS_IAC_FUNDAMENTALS` module, policy enforcement connects desired infrastructure descriptions with plan reviews, least privilege, secrets management, and secure CI/CD. This article focuses on two risk areas: unintended publicly exposed resources or services, and permissions broader than necessary.

## 1. What Are Publicly Exposed Resources and Overly Permissive Access?

A **publicly exposed resource** is a resource accessible from the Internet or from a broader network scope than intended. Depending on the service type, public exposure can come from a public IP address, public endpoint, firewall rule, bucket policy, ACL, DNS, load balancer, or network access configuration.

**Overly permissive access** occurs when an identity or workload is granted more actions, resources, or access scope than required. Common signs include wildcard actions, wildcard resources, full administrative privileges, trust policies allowing unrestricted principals, or permissions shared with all users.

The two issues can combine. A service with a public endpoint that enforces strong authentication and grants only least privilege may be a valid design. Conversely, an internal service still carries risk if its role has administrative rights over the entire account. Policies must evaluate both the access path and the permissions an identity can exercise.

## 2. Common Forms of Public Exposure

### Opening Network Ports to the Internet

An inbound rule allowing `0.0.0.0/0` means any IPv4 address can initiate connections to the specified port, subject to other network and service layers. For IPv6, the equivalent range is `::/0`.

Example risky AWS security group configuration:

```hcl
resource "aws_security_group" "application" {
  name = "application-access"

  ingress {
    description = "SSH from anywhere"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
```

This rule opens SSH to the entire IPv4 Internet. Similar configurations for RDP (typically TCP 3389), database administration ports, or service management interfaces must be reviewed strictly.

The `0.0.0.0/0` range is not always wrong. A load balancer serving a public website may need to accept HTTPS from the Internet. Policies should focus on sensitive ports, resource types, environments, protocols, and service context rather than mechanically blocking every public endpoint.

### Public IPs and Public Endpoints

A virtual machine having a public IP does not mean every port is reachable; security groups, network ACLs, firewalls, and OS configurations still govern traffic flows. Nevertheless, a public IP expands the attack surface and requires clear justification.

Signs to check:

- backend servers or databases have public IPs even though they only need internal access;
- public load balancers lack a public business requirement;
- administrative ports are open to the Internet;
- management services or metadata endpoints are reachable from untrusted networks;
- IPv6 is left open even though IPv4 rules were restricted.

### Public Storage and Data

Object storage, file shares, or storage services can become public across multiple layers: public access blocks, bucket/container policies, ACLs, IAM bindings, or static website hosting settings. Checking only one attribute is insufficient if other access paths remain.

For example, with AWS S3, a reference configuration to block public access at the bucket level:

```hcl
resource "aws_s3_bucket_public_access_block" "data" {
  bucket = aws_s3_bucket.data.id

  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
```

These flags are an important protection layer for the bucket, yet bucket policies, IAM, access points, and other sharing settings must still be reviewed according to the usage model. If an enterprise intentionally publishes public content, data scope must be restricted and an owner confirmed.

### Public Sharing Permissions

Some platforms represent public access via special principals such as `allUsers`, `Everyone`, anonymous, or wildcard principals. These bindings can allow unauthenticated users to read or modify resources.

Policies must distinguish approved public read access for public content from write, administrative, or sensitive data access. Public write permissions typically carry far higher risk than public read on approved website assets.

## 3. Overly Broad IAM Permissions

IAM defines which identities can perform which actions on which resources, under which conditions. An overly broad policy increases blast radius if credentials leak or a workload is compromised.

### Action and Resource Wildcards

Example IAM policy with an overly broad scope:

```hcl
data "aws_iam_policy_document" "admin_like" {
  statement {
    effect    = "Allow"
    actions   = ["*"]
    resources = ["*"]
  }
}
```

`actions = ["*"]` allows every action applicable under service and policy evaluation; `resources = ["*"]` extends the scope to every resource supported by the action. This combination approaches broad administrative access and is usually unsuitable for application or pipeline roles.

Least privilege design should:

- grant only the actions genuinely needed;
- restrict resource ARNs or corresponding resource scopes;
- use conditions where possible, such as restricting region, tags, source identity, or endpoints;
- separate read, plan, and resource-modification permissions;
- separate deployment permissions by environment and workload;
- periodically review unused permissions.

### Trust Policies and Assume Role

A trust policy defines who can assume a role. A role with narrow permissions whose trust policy allows any principal or untrusted workload to assume it can still be abused.

When using OIDC federation for CI/CD, restrict the issuer, audience, and claims such as repository, branch, workflow, or protected environment according to platform capabilities. Never let arbitrary pull requests from forks assume a production deployment role.

### Read Permissions Must Also Be Restricted

Read permissions can expose network topology, resource names, metadata, logs, or state containing sensitive data. Least privilege applies to read, list, describe, and download actions as well—not only write or delete permissions.

## 4. Policy Design Principles

An effective policy must clearly state what is prohibited, what is allowed, and under what circumstances an exception can be granted.

### Align with Risk and Context

Examples:

- Block SSH/RDP from the Internet on production servers.
- Block public access on buckets containing internal or sensitive data.
- Block IAM wildcard admin permissions for regular workloads.
- Require public endpoints to have an owner, business justification, and approval.
- Allow public HTTPS on load balancers labeled as public services.
- Require databases to accept connections only from approved application security groups or subnets.

Do not write rules based solely on resource names. Use resource types, configuration attributes, environments, tags/labels, and inspectable data fields.

### Distinguish Hard Rules and Warnings

| Policy Level | Behavior | Suitable Cases |
|---|---|---|
| Audit/Informational | Record violation without blocking | Gathering a baseline and identifying false positives |
| Warning/Advisory | Display warning, require review | Risks needing inspection that may be valid in context |
| Soft enforcement | Exceptions permitted via authorized approvers | Rules requiring approval or justification |
| Hard enforcement | Block plan/apply on violation | Mandatory security requirements, e.g., prohibiting public admin access |

Exact names and behavior depend on the tool. For example, Sentinel in HCP Terraform has enforcement levels such as advisory, soft-mandatory, and hard-mandatory. With OPA or other tools, teams must clearly define fail/warn behavior and how pipelines handle outcomes.

## 5. Source Code Checks and Plan Checks

There are two main checkpoints for evaluating policies:

1. **Static/source scan:** analyzes Terraform files, CloudFormation, Kubernetes manifests, or templates before accessing state and providers.
2. **Plan evaluation:** analyzes computed plan output to see which resources will be created, updated, replaced, or deleted and their projected post-change attributes.

Source scans give early feedback and can run on pull requests without cloud credentials. Plan evaluation has clearer visibility into change impact and values resolved by providers/data sources. Both approaches complement each other.

For example, a module may have a `public_access` variable without a concrete value assigned in source code. A source scan may be unable to conclude the final configuration. When the plan runs with production variables, a policy can evaluate the actual value and decide whether to permit it.

### Common Tools

| Tool | Common Usage | Points to Note |
|---|---|---|
| Checkov | Scans IaC configurations and checks security/compliance rules | Choose appropriate frameworks, rules, and severity levels; handle justified exceptions |
| Trivy config | Analyzes cloud/IaC configurations against rules | Keep database/rules updated and verify supported format coverage |
| Open Policy Agent (OPA) + Conftest | Writes policies in Rego and evaluates JSON/YAML, including Terraform plan JSON | Requires standardizing inputs, policy versioning, and pipeline deny handling |
| Sentinel | Enforces policies in supported platform workflows, such as HCP Terraform | Depends on the platform and configured enforcement levels |
| Cloud-native policy services | Evaluates configurations or actions against cloud provider policies | Can add organization/account-level controls after IaC runs |

No single tool detects every form of public exposure or IAM over-permission. Results depend on rule sets, versions, schemas, and input data. Use a targeted set of checks with clear goals rather than enabling every rule without classification.

## 6. Example Policy Checking SSH Open to the Internet

Terraform can export a plan in JSON format:

```shell
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

The plan JSON file may contain sensitive information. Store it in a protected workspace/artifact and delete it according to policy. Do not commit this file to the repository.

The Rego example below illustrates denying security group changes that allow SSH from the entire IPv4 Internet. Exact resource schemas must match the provider and resource types used by the project:

```rego
package terraform.security

import rego.v1

deny contains msg if {
    some rc in input.resource_changes
    rc.type == "aws_security_group"
    some rule in rc.change.after.ingress
    some cidr in rule.cidr_blocks
    cidr == "0.0.0.0/0"
    rule.from_port <= 22
    rule.to_port >= 22
    msg := sprintf("%s opens SSH from the entire IPv4 Internet", [rc.address])
}
```

The policy inspects resource changes in the plan, searching for inbound rules covering port 22 and CIDR `0.0.0.0/0`. If the project uses `aws_vpc_security_group_ingress_rule`, IPv6, or other rule structures, corresponding rules must be added. Do not assume a single sample policy covers every schema or network path.

### Expanding Checks

Additional cases can be covered:

- IPv6 `::/0` for administrative ports;
- RDP or other management ports;
- publicly exposed database ports;
- public IPs on disallowed workloads;
- storage policies granting anonymous/public principals;
- IAM policies allowing `Action: "*"` and `Resource: "*"`;
- trust policies allowing overly broad principals or federated subjects.

Policies should return concrete messages containing the resource address, violating attribute, and remediation guidance so developers can resolve issues quickly.

## 7. Example Narrowing IAM Permissions

Instead of granting wildcards, an application's role should have only the required actions and resources. Illustrative policy example for reading a group of objects by prefix:

```hcl
data "aws_iam_policy_document" "application_read" {
  statement {
    effect = "Allow"

    actions = [
      "s3:GetObject"
    ]

    resources = [
      "arn:aws:s3:::company-app-data/reports/*"
    ]
  }
}
```

This is only an example for reading objects under a single prefix. The application may also need `s3:ListBucket` on the bucket with a prefix-restricting condition; exact permissions must be determined from actual workload behavior. Do not add broad permissions just to make access errors disappear.

When reviewing IAM policies, check:

- whether actions match actual requirements;
- whether resource scopes use overly broad wildcards;
- whether effects and conditions are appropriate;
- whether principals/trust relationships are properly restricted to the right workload;
- whether permissions allow creating or modifying other roles;
- whether permissions to read state, secrets, or logs are necessary.

## 8. Managing Exceptions for Public Resources

Some resources are public by design: websites, API gateways, CDNs, DNS endpoints, or load balancers. If policies block every public resource, teams may create uncontrolled exceptions or try to disable rules.

Exceptions must be structured and time-bound:

- accountable owner;
- business justification and type of data exposed;
- exact scope: resource, port, protocol, principal, or endpoint;
- compensating controls such as WAF, authentication, rate limiting, logging, and monitoring;
- approver matching the risk level;
- start time and expiration date;
- review or revocation process.

For example, a public load balancer serving HTTPS may be allowed when accompanied by an `exposure=public-approved` tag, an owner, and a ticket reference. Policies can still prohibit public SSH/RDP on the same workload. Do not rely on a single tag as sufficient proof if anyone editing code can attach that tag themselves; bind exceptions to approvals or trusted metadata from a governance system.

### Avoiding Permanent Exceptions

Exceptions without expiration dates easily become long-lived vulnerabilities. Automatically remind owners prior to expiration, periodically verify actual configurations, and require approved renewals. When the public requirement ends, remove the exception and tighten access paths.

## 9. Enforcement in CI/CD

A pipeline can place policy checks at multiple steps:

1. **Pull request:** scan source code to catch public exposure and wildcard permissions early.
2. **After plan:** pass plan JSON to the policy engine to check final configurations and projected changes.
3. **Before apply:** verify approval, artifact, commit, workspace, and policy status.
4. **After apply:** use cloud policy/configuration monitoring to detect drift or out-of-band IaC changes.

General flow:

```mermaid
flowchart TD
    A[Pull Request] --> B[Format, Validate, and Static Scan]
    B --> C[Terraform Plan]
    C --> D[Policy Evaluation on Plan]
    D --> E{Policy pass?}
    E -- No --> F[Block and return diagnostics]
    E -- Yes --> G[Review and Approval]
    G --> H[Apply exact approved Plan]
    H --> I[Cloud Config/Runtime Monitoring]
    I --> J[Detect drift or new public exposure]
```

### Fail Closed and Fail Open

When the policy engine or checking service is unavailable, pipelines need predetermined behavior:

- **Fail closed:** disallow apply if policies cannot be evaluated. Appropriate for mandatory production security rules.
- **Fail open:** allow proceeding when the policy service fails. May be considered for advisory checks or low-risk environments, but must be logged and limited.

Do not leave this behavior to chance based on how scripts happen to be written. The pipeline must clearly surface whether policy checks ran successfully and whether the result was pass/deny or unable to evaluate.

### Policy Versioning

Policies are source code and must be reviewed, tested, and versioned like IaC. When rules change, teams must know which commit or policy version evaluated a plan. A plan approved under an old policy may no longer satisfy a new policy; for security-impacting changes, re-evaluate before apply.

## 10. Reducing False Positives and Improving Rule Quality

An overly broad policy can block valid configurations, forcing teams to create frequent exceptions. An overly narrow policy misses dangerous access paths.

To improve:

1. Start from the threat model and risks expressible through configuration attributes.
2. Identify exact resource types and actual provider schemas.
3. Write tests for both violating and permitted cases.
4. Run in audit/advisory mode before switching to mandatory blocking if the organization lacks a baseline.
5. Attach error messages specifying the resource, attribute, and remediation guidance.
6. Track false positives and exceptions; do not turn off an entire rule just for a special case.
7. Re-evaluate when providers, modules, or policy engines upgrade versions.

Tests should cover IPv4 and IPv6, ingress and egress, public read and public write, IAM action wildcards and resource wildcards, as well as controlled approved public cases.

## 11. Combining Policies with Runtime Drift Detection

Policies checking IaC at pull request or plan time cannot prevent all post-deployment changes. Operators may edit security groups in the console; another service may add a public binding; a policy may be modified outside the repository.

Therefore, combine:

- policy as code before apply to block non-compliant configurations;
- IAM and resource-level controls to restrict direct modifications;
- cloud configuration monitoring or security posture management to detect actual state;
- periodic plans to compare state and configuration;
- alerts when public exposure or broad permissions appear out of process;
- drift remediation workflows with owners and reviews.

Not all drift should be overwritten automatically. Determine whether the change was intentional, its service impact, and how to bring state back into compliance without causing outages.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking `0.0.0.0/0` only, skipping `::/0` | IPv6 paths may remain publicly open | Check both IPv4 and IPv6 |
| Prohibiting all public endpoints | Blocks intentional websites/APIs | Policy by service type, port, data, and approval |
| Checking public IPs only | Misses public storage, load balancers, or policy bindings | Inspect multiple network, service, and IAM layers |
| Checking action wildcards only | Misses resource wildcards or overly broad trust policies | Evaluate action, resource, principal, and condition together |
| Scanning source code only | Misses variable values and attributes resolved at plan time | Add policy evaluation on plans |
| Treating tags added by code authors as approvals | Proposers can self-grant exceptions | Bind exceptions to approvals/trusted metadata |
| Policy engine errors yet pipeline still applies | Changes go unchecked | Define fail closed/open by risk and report status clearly |
| No post-deployment checks | Drift can reopen resources | Combine monitoring, alerts, and periodic plans |
| Rules without tests | Easily misblocks or misses configurations | Write pass/deny tests and check against provider schemas |

## 13. Recommended Practical Workflow

When introducing policies controlling public exposure and access permissions to an IaC repository, follow these steps:

1. Inventory resource types that can become public: network rules, public IPs, load balancers, storage, database endpoints, and identity bindings.
2. Identify sensitive permissions: admin actions, action/resource wildcards, trust policies, and secret/state read access.
3. Write policies with clear conditions by resource type, attributes, environment, and data.
4. Create tests for violations and valid exceptions, including both IPv4 and IPv6.
5. Run static scans on pull requests without production credentials.
6. Run policy evaluation on plans within the proper workspace and environment.
7. Block mandatory violations; require approval and justification for exceptions.
8. Bind policy results to the commit, plan artifact, and policy version.
9. Apply the exact approved plan using a least-privilege identity.
10. Monitor actual state, detect drift, and review exceptions periodically.

## 14. Self-Check

For an application with a public load balancer, private backend servers, and a bucket storing reports, answer:

- Which components need to be public by design and which must remain private?
- Which rules allow `0.0.0.0/0` or `::/0`; which ports are sensitive?
- Through which ACLs, policies, or bindings could the bucket become public?
- Do IAM roles have action/resource wildcards or overly broad trust policies?
- Which policies require hard blocking, which should only warn, and which cases qualify for exceptions?
- How do you ensure proposers cannot attach labels themselves to bypass policy?
- Why must both source code and plan JSON be checked?
- If the policy engine fails to operate, how must the pipeline behave?
- After apply, which tools detect configurations opened publicly outside IaC?

Controlling public exposure and overly permissive access requires combining clear rules, context-aware evaluation, least privilege, and continuous monitoring. When policies are checked from pull requests through plans to operational state, teams can prevent risky configurations before deployment and detect deviations from security standards early.
