# Limitations of Policy Checks on Design and Actual Behavior

Policy as Code helps teams translate security, compliance, cost, and operational rules into automated checks within the Infrastructure as Code (IaC) workflow. For example, a policy can reject production storage without encryption, require databases to have backups, or restrict allowed machine types. As a result, many configuration errors can be caught before changes are applied.

However, a passing policy check does not prove that the overall infrastructure design is secure, meets requirements, or will operate properly in reality. A policy only evaluates the data it receives, at the moment it runs, according to the conditions encoded in it. It may fail to see post-deployment behavior, out-of-scope relationships, manual changes, or misuse that is syntactically valid yet wrong in intent.

Therefore, policy enforcement should be understood as one control layer in a multi-layered system. Policies help detect and prevent known cases; design reviews, testing, access controls, runtime observability, and periodic assessments remain necessary to examine risks beyond policy's reach.

## 1. What Do Policies Check?

A policy is a set of rules evaluating configurations, change plans, resources, or behaviors against an agreed standard. In IaC, policies can run at several points:

- **During source code review:** checking structure, input values, approved modules, and conventions.
- **On the plan:** evaluating resources scheduled to be created, updated, replaced, or deleted before apply.
- **During deployment:** platforms can evaluate policies when APIs receive resource create or update requests.
- **After deployment:** configuration management tools or cloud services inspect existing resources and detect non-compliant changes.
- **During operations:** security and monitoring systems detect events, access, or behaviors violating rules.

These layers are not equivalent. A source-code policy can catch a missing configuration field yet will not know if the live resource was modified later. A plan policy knows more about projected changes, yet still reflects only the data and state included in the plan. Runtime policies or posture management tools can see actual state at check time, yet do not necessarily predict a change's impact before it happens.

## 2. What Are the Limitations of Policies on Configurations and Plans?

Policies in IaC pipelines typically evaluate a representation of a configuration or plan. With Terraform, a pipeline can generate a plan and pass its JSON representation to a policy tool for evaluation.

For example, a simple rule might require every newly created S3 bucket resource to declare encryption:

```rego
package terraform.guardrails

deny[msg] {
  some i
  resource := input.resource_changes[i]
  resource.type == "aws_s3_bucket"
  resource.change.actions[_] == "create"
  not resource.change.after.server_side_encryption_configuration
  msg := sprintf("S3 bucket %s must declare encryption configuration", [resource.address])
}
```

The Rego snippet above only illustrates how to think about policies over a plan structure; exact JSON schemas, attribute representations, and encryption policies must be checked against the Terraform/provider version and organizational requirements. A production policy must properly handle updated resources, replaced resources, inherited configurations, or encryption configured via separate mechanisms.

Even when a policy runs correctly, limitations remain:

- It inspects only resources and fields present in the input; missing or not-yet-computed data can yield incomplete results.
- It may evaluate only changes in the current plan, not all existing resources or changes from other systems.
- A declared attribute does not guarantee the service finished configuring or is operating properly.
- Policies do not automatically understand business intent unless that intent is expressed as inspectable data and rules.
- A simple rule may miss equivalent configuration patterns or misjudge valid exceptions.

A plan is a snapshot of a single evaluation, tied to specific code, state, providers, and time. If any of those factors change, an earlier policy result is no longer sufficient evidence for a new apply.

## 3. Checking Attributes Does Not Equal Reviewing Design

Policies excel at concrete conditions expressible in clear logic. Examples:

- Production resources must enable encryption.
- Databases must have backups or deletion protection.
- Security groups must not open SSH to the entire Internet.
- Resources must carry owner, environment, and cost center tags.
- Deployments are permitted only in approved regions.
- Certain machine types or services must not exceed cost limits.

These conditions are useful yet insufficient to evaluate overall design. A security group that does not open port 22 to the entire Internet may still allow access from an overly broad network range. An encrypted database may still sit in a public subnet, have overly broad access permissions, or lack a viable recovery plan.

Good design requires examining relationships among components, data flows, trust boundaries, threat models, fault tolerance, recovery requirements, and failure behavior. Policies can check only modeled relationships and observable data. They do not replace architecture design, threat modeling, or expert human review.

For example, a policy can require all production workloads to use private subnets. Yet to know whether the architecture is secure, the team must also check route tables, NAT or egress paths, internal endpoints, DNS, security groups, identity permissions, and administrative access paths. A `map_public_ip = false` attribute alone does not prove a workload is unreachable from the Internet.

## 4. The Gap Between Declared Configuration and Runtime Behavior

IaC describes and manages resource state. Actual behavior also depends on applications, data, traffic, identities, external systems, service health, and post-deployment changes.

A policy can confirm:

- A database has encryption enabled.
- A bucket has versioning enabled.
- A VM is placed in a designated subnet.
- A role lacks certain prohibited permissions.

Yet those checks do not automatically prove that:

- The application accesses only the data it is authorized to access.
- No credentials have leaked or been abused.
- Backups can actually be restored within target recovery times.
- Data is properly encrypted across every path and every copy.
- A service cannot be exploited via application vulnerabilities or runtime configurations.
- The system withstands zone failures, traffic spikes, or external dependencies.

To evaluate runtime behavior, combine health checks, integration tests, effective permission reviews, audit logs, metrics, traces, vulnerability scanning, and recovery drills. Some rules also require continuous monitoring after IaC apply finishes.

## 5. Drift and Check Timing

Policies may run on pull requests or before apply, yet actual state can change after the check. An engineer might edit a security rule directly in the cloud; a service might alter an attribute; another system might create a new resource; or an emergency action might cause the environment to diverge from source code.

This is configuration drift. If a policy evaluates only the plan of a new commit, it may miss another resource that was altered manually—especially when that resource sits outside state or the current plan's scope.

Therefore, coordinate:

1. Pre-apply policy checks to block non-compliant changes.
2. Periodic reconciliation across state, code, and live resources.
3. Posture management tools or cloud configuration services for broader visibility.
4. Audit logs to detect which person or system modified a resource.
5. Drift-handling workflows to determine whether changes were intentional before fixing.

Do not automatically remediate every policy finding without assessing context. A change may be a temporary emergency mitigation, or a rule may misflag an approved exception. Identify the owner, impact, and remediation plan before returning the system to standard state.

## 6. Dependence on Data Quality and Observation Scope

Policies can reach conclusions only from the data they receive. Data may be missing, unknown at plan time, insufficiently enriched, or unrepresentative of final platform state.

Common scenarios:

- Values are marked unknown by the provider in the plan because they are determined only after resource creation.
- The policy does not receive data from another module or workspace.
- A resource was created outside IaC and thus does not appear in the plan.
- A provider does not yet support a new attribute or represents it differently than the policy expects.
- An external API or data source is unavailable, causing the policy to evaluate an incomplete dataset.
- The policy checks only one resource type while missing equivalent services or alternative deployment patterns.

If a policy does not clearly distinguish `false`, `null`, unknown, and missing fields, it can produce incorrect outcomes. For critical conditions, define how insufficient data is handled: reject deployment (fail closed), require manual review, or conditionally allow based on risk level. Never treat missing data as compliant by default.

Evaluation scope must also be declared. A policy running on a root module's plan does not necessarily inspect resources managed by other states, shared resources, or external services. Reviewers must know precisely what was checked and what lies outside scope.

## 7. False Positives and False Negatives

Policies can produce two types of wrong results:

- **False positive:** flagging a configuration as violating even though it meets requirements. For instance, a policy accepts only one specific encryption attribute and rejects an equivalent platform-supported encryption mechanism.
- **False negative:** allowing a risky configuration because the rule fails to recognize that violation pattern. For instance, a policy forbids only `0.0.0.0/0` while missing a very broad public CIDR range or another access path.

Persistent false positives can drive engineers to bypass or disable policies. False negatives create a false sense of security because pipelines are green while risk remains.

To reduce both:

- Write policies aligned with actual requirements and risks rather than a single field name or syntax.
- Test valid, invalid, boundary, missing-data, and exception cases.
- Evaluate policies across multiple provider/resource types if requirements span multiple platforms.
- State violation reasons and remediation guidance clearly.
- Track rejection counts, exceptions, and review outcomes to spot noisy rules.
- Revisit policies when providers, APIs, or internal standards change.

## 8. Risks When Policies Are Improperly Implemented

A policy suite itself can become a source of risk if not managed like critical source code.

### Untested Rules

A small change in a policy can block all pipelines or allow dangerous configurations. Policies need unit tests with representative inputs, integration tests against real plans, and reviews like other IaC changes.

### Policies Not Wired to Enforcement Points

A rule sitting in a repository that is never invoked by pipelines or platforms creates no enforcement. Verify that policies are actually loaded, which version runs, which scope is evaluated, and how failures behave when the engine is unavailable.

### Bypass Risks

If users hold permissions to run apply directly using broader credentials than the pipeline, they can skip CI policy steps. If policies run only on one branch or one workflow type, changes from other deployment paths may go unchecked.

### Overly Broad Policy Modification Permissions

If the same person can edit a policy, self-approve, and deploy production changes, the control layer can lose effectiveness. Critical policies require independent reviews, branch protection, and separation of duties.

### Uncontrolled Exceptions

A skip or exemption mechanism lacking justification, owner, and expiration can turn into a permanent bypass. Exceptions require narrow scope, approval, expiration, and resolution evidence.

## 9. Combining Multiple Policy and Control Layers

No single checkpoint sees every risk. A sound control architecture places layers at appropriate times:

| Layer | Example Checks | Primary Limitation |
|---|---|---|
| Source code review | Approved modules, required variables, config conventions | Does not prove live state or runtime behavior |
| Plan policy | Resources to create/update/delete, region, encryption, tags | Depends on plan data and state scope |
| Admission/platform policy | Platform requirements when creating or updating resources | May not inspect overall design or applications |
| Posture/configuration monitoring | Existing resource configurations and drift | Typically detects after changes have occurred |
| Runtime security/observability | Behavior, access, traffic, logs, and events | Requires monitoring setup, data, and response capability |
| Testing and drills | Integration, load, backup restore, failover | Covers only tested scenarios |

For example, plan policies can block unencrypted production databases; platform policies prevent creating non-compliant databases; posture tools detect manual changes; audit logs record the actor; periodic drills verify backups restore cleanly. These layers complement one another.

## 10. Choosing Appropriate Enforcement Levels

Policies do not have to reject every case right from the start. Enforcement levels should match rule certainty and risk severity.

Common levels:

- **Informational:** log or alert so teams understand current posture.
- **Advisory/warn:** display violations without blocking the pipeline yet.
- **Review required:** require an authorized person to review exceptions or impact.
- **Hard deny:** reject changes violating mandatory rules.

Clear, high-risk rules—such as prohibiting public access for sensitive data types—can use hard deny. Context-dependent rules or those lacking complete data can start as warnings requiring review, then escalate once verified.

Do not downgrade critical policies to warn just to keep pipelines green. Conversely, hard deny on an untested rule can block valid work and encourage bypasses. Measure impact, test beforehand, and define incident handling paths.

## 11. Responsible Exception Management

Some cases need temporary exceptions, such as incident response, piloting a new service, or migrating legacy resources that cannot immediately satisfy new standards.

An exception should specify:

1. Which policy is waived or which condition is allowed to differ.
2. Specific resources, environments, and scope.
3. Business or technical justification.
4. Residual risk and mitigating measures.
5. Requester and approver.
6. Expiration timestamp and accountable owner for resolution.
7. Related evidence or tickets.

Exemptions should be stored in a version-controlled management system or approved workflow. Do not add a global `skip_policy = true` variable across all environments without permission constraints and auditing. Expired exceptions must be automatically reviewed or revoked.

## 12. Testing and Maintaining Policies

Policies must be developed, reviewed, and released like production source code. The workflow should include:

1. Describe the risk or requirement the policy must control.
2. Identify data sources, execution timing, and evaluation scope.
3. Write rules with actionable error messages.
4. Create tests for passing, violating, boundary, unknown, and missing-data cases.
5. Dry-run on representative plans across multiple environments and resource types.
6. Assess false positives/false negatives and pipeline impact.
7. Conduct independent reviews, version the policy, and release via workflow.
8. Monitor outcomes, exceptions, drift, and provider/API changes.
9. Periodically review whether rules still accurately reflect requirements and risks.

Each policy should have an owner, purpose, requirement source, enforcement level, scope, test cases, and remediation guidance. When a policy changes, know which pipelines consume the new version and how to roll back to a prior version if errors occur.

## 13. Practical Scenario

A team deploys cloud storage for an application. Pull request policies inspect the resource plan and reject production buckets lacking declared encryption, versioning, or an owner tag. Another policy restricts deployment regions. Pipelines show specific messages and require reviewers to confirm the plan.

After deployment, a posture management service continues inspecting live buckets. Audit logs record configuration changes and actors. An alert detects a bucket manually edited to turn off versioning. The team determines whether it was an emergency operation or an unauthorized change, then updates IaC or restores the configuration per workflow.

Still, those policies do not prove data is recoverable. The team must run periodic restore tests, check application access permissions, review logs, and verify retention. If the application can share data externally via another API, data flows and application-layer permissions must also be evaluated.

This scenario shows IaC policies block certain misconfigurations pre-deployment, posture monitoring detects post-deployment drift, and runtime testing/observability evaluate real behavior. Passing at one layer does not substitute for evidence from the other layers.

## 14. Key Takeaways

- Policies evaluate only the data, scope, and point in time provided to them.
- Plan policies do not automatically prove overall design security or correct runtime behavior.
- A declared attribute does not guarantee a service finished configuring or is operating correctly.
- Distinguish code checks, plans, admission, post-deployment posture, and runtime monitoring.
- Unknown, missing, or out-of-scope data can cause policies to miss risks; define explicit handling rules.
- Test policies to reduce false positives, false negatives, and bypass risks.
- Wire policies to proper enforcement points, protect modification rights, and enforce independent approvals.
- Exceptions need justification, scope, approvers, mitigating controls, and expiration dates.
- Combine policies with architecture reviews, tests, audit logs, drift detection, and runtime security.
- Maintain policies as platforms, providers, security requirements, and threat models evolve.

Policy enforcement creates valuable automated guardrails, yet only within the boundaries of modeled conditions and observable data. To evaluate design and actual behavior, teams must combine policies with architecture reviews, testing, access control, runtime monitoring, and drift-handling workflows. A multi-layered approach prevents a false sense of security from a green pipeline and provides clearer evidence of system control coverage.
