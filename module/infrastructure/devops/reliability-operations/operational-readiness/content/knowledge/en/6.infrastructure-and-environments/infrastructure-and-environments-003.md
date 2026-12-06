# Managing Infrastructure Configuration as Code and Retaining Change History

A service may run reliably today yet become difficult to operate after a minor change to networking, access permissions, resource limits, or load balancer settings. If configurations live only inside a cloud management console or are changed manually across multiple accounts, operations teams struggle to answer who made a change, why it was made, which environments were affected, and how to recreate the previous state.

Managing infrastructure configuration as code (Infrastructure as Code – IaC) puts manageable infrastructure and configuration definitions into source files stored in version control and applied through a reviewable, testable, and auditable workflow. Change history allows teams to trace decisions, correlate changes with releases, and investigate root causes when production issues arise.

Within module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, IaC supports operational readiness assessment by clarifying what infrastructure is created, which configuration is in effect, who owns changes, and what evidence proves the environment was properly prepared. It is part of change management across the service lifecycle alongside ownership, SLI/SLOs, capacity, alerting, runbooks, and incident response.

## 1. What Problems Does IaC Solve?

Traditional infrastructure was often created and edited through direct operations: creating VMs in a console, modifying security groups, expanding disk volumes, or changing environment variables by hand. Such actions may be necessary in emergencies, yet if they are not recorded and brought back under managed workflows, actual state diverges from the documentation and configuration the team believes it is running.

IaC describes infrastructure as code or declarative configuration. The IaC tool reads that description, compares it with current state, and creates or updates resources to reach the desired state. Depending on the toolchain, definitions may use Terraform, Pulumi, CloudFormation, Bicep, Ansible, or other deployment and platform configurations.

IaC provides several operational benefits:

- **Reproducible:** new environments can be provisioned from the same controlled definition.
- **Reviewable upfront:** changes are read and discussed in pull requests before being applied.
- **Auditable history:** shows who proposed, who approved, what changed, and when it was applied.
- **Reduces drift across environments:** the same module or configuration template can be used for development, staging, and production with distinct parameters.
- **Testable:** validation, linting, policy checks, security scans, and plans can run before real changes occur.
- **Supports recovery:** previous configurations can be identified to craft a controlled corrective change.
- **Clarifies ownership:** each piece of infrastructure has a defined repository, module, owner, and approval process.

IaC does not automatically make infrastructure safe or correct. A misconfiguration automatically deployed across multiple environments can amplify an incident faster than manual edits. IaC quality depends on module design, testing, access controls, state management, review discipline, and how discrepancies between code and live environments are handled.

## 2. Design Principles for Infrastructure Configuration as Code

### 2.1. Defining the Desired State

In a declarative model, the team describes the desired outcome—for instance, a network with specific subnets, routes, policies, and limits. The tool determines the operations required to bring existing infrastructure toward that state.

In an imperative model, the team specifies step-by-step actions—such as creating a subnet, attaching a route, then updating a policy. Both approaches have their place. Declarative configuration is usually more convenient when comparing desired state with actual state; imperative scripts can suit one-off tasks or supporting workflows. Regardless of approach, impacts must be inspectable and history must be retained.

An infrastructure definition should clearly state:

- Which resources or services are managed.
- Which attributes are mandatory and which are permitted to vary by environment.
- Dependencies and required ordering between resources.
- Resource limits, quotas, deployment regions, and network constraints.
- Identities and permissions required by the resource or workload.
- Conditions for modifying, replacing, or deleting resources.
- How observability, backups, recovery, and failure handling work.

Avoid leaving critical values as implicit tool defaults or solely in an operator's memory. If a limit affects capacity or security, declare it explicitly and document the rationale.

### 2.2. Organizing Code by Module and Responsibility

An IaC module encapsulates a well-bounded slice of infrastructure, such as networking, container clusters, databases, storage, or workload identities. Modules can be reused, but parameter counts must be kept bounded so they do not become hard-to-understand abstractions.

A reference repository layout:

```text
infrastructure/
  modules/
    network/
    application-runtime/
    database/
    observability/
  environments/
    development/
      main.tf
      variables.tf
      outputs.tf
    staging/
      main.tf
      variables.tf
      outputs.tf
    production/
      main.tf
      variables.tf
      outputs.tf
  policies/
  tests/
  README.md
```

This is an illustrative layout. Separate repositories per environment or resource group may be used if access boundaries and lifecycles require it. Regardless of structure, avoid copying entire configurations across environments and editing each copy manually, as copies quickly diverge.

For example, a root module can invoke a shared module with environment-specific values:

```hcl
module "application_network" {
  source = "../../modules/network"

  environment       = "production"
  address_range     = var.production_address_range
  private_subnet_count = 3
  enable_flow_logs  = true
  owner             = "checkout-platform"
}
```

Values such as CIDR ranges, subnet counts, or owner labels must match the real architecture. Do not copy illustrative network addresses into active environments without checking for conflicts and IP planning.

Modules need a clear usage contract: inputs, outputs, versions, required permissions, created resources, limits, and upgrade paths. When a module is used in many places, interface or behavior changes can have wide blast radius; therefore, versioning and controlled upgrade procedures are essential.

### 2.3. Separating Source Code, Parameters, and Secrets

IaC code describes structure and configuration. Environment parameters supply values that vary across development, staging, and production. Secrets such as passwords, tokens, private keys, and credentials must be managed through a secret manager or equivalent secure mechanism.

Never write secrets directly into:

- `.tf`, YAML, JSON, or other committed configuration files.
- Default variables or examples in public documentation.
- Pull requests, commit messages, pipeline outputs, or plan logs.
- Unprotected state files.

References to secrets may be declared in code, while actual secret values are fetched via proper authentication when running pipelines or workloads. Review both logs and outputs, as some tools can expose sensitive values if masking is misconfigured.

## 3. Retaining Change History with Version Control

Git or an equivalent version control system stores the history of infrastructure definitions. Every change should carry enough context for others to understand its rationale and impact, rather than an opaque commit message.

### 3.1. What Audit Trail Should a Change Have?

An infrastructure change can be linked to:

- An issue, change request, or ticket describing the need.
- A pull request containing the diff, rationale, scope, and risks.
- Proposer, reviewers, and approvers.
- Results of validation, tests, policy checks, security scans, and plans.
- Plan artifacts or impact summaries retained per organizational policy.
- Run or deployment ID, target environment, and apply timestamp.
- Post-apply results, health checks, and dashboard links.
- Remediation or rollback steps if the change causes unintended impact.

Commit messages and pull requests should describe operational intent. For example, "limit checkout database connections to preserve peak headroom" is far more useful than "update database." If an emergency change is applied directly in production, create a follow-up record afterward and reconcile the configuration back into code-managed state.

### 3.2. Git History Example

```text
commit 8c31a2f
Author: platform-team
Date:   2026-12-01

    Add production network flow logs

    - Enable flow log collection for production subnets
    - Route logs to the approved observability account
    - Add retention and access policy references
    - Link change request CHG-1842
```

This history tells investigators which change entered the repository and links to the corresponding request. It does not prove the change was applied successfully or that production is running the exact configuration. Pipeline evidence and post-deployment checks are still required.

### 3.3. Review Rules and Branch Protection

A review process should specify:

- Who can propose changes and who can merge.
- Which directories or modules require specialized reviewers.
- When approvals are required from platform, operations, security, or service owners.
- Which automated checks must pass before merging.
- How emergency changes are handled and the requirement for retrospective review.
- How main branches, release tags, and approved artifacts are protected.

For high-impact changes such as network routes, IAM permissions, public exposure, database deletion, encryption, or deployment region changes, require domain-expert reviewers and resource owners to confirm impact. Allowing one person to author and self-approve critical changes weakens separation-of-duties controls.

Reviews must examine the diff and impact, not merely check whether the pipeline is green. Useful review questions include: which resources are created, replaced, or deleted? Is there downtime? Are permissions widened? Does it increase cost or exceed quotas? Does it affect backups, logs, alerts, or recovery plans? Can it be applied incrementally, or must multiple dependencies change together?

## 4. Controlled Change Application Process

A typical IaC workflow covers proposal, checks, planning, approval, application, and verification. Organizations may automate to different degrees, but control gates and decision trails must be preserved.

```mermaid
flowchart TD
    A[Change request or issue] --> B[Edit IaC on a branch]
    B --> C[Format, validate, and static checks]
    C --> D[Module tests, policy, and security scans]
    D --> E[Generate plan and inspect impact]
    E --> F[Review by owner and relevant teams]
    F --> G{Approved?}
    G -->|No| B
    G -->|Yes| H[Merge and apply via pipeline]
    H --> I[Verify actual state and telemetry]
    I --> J{Criteria met?}
    J -->|Yes| K[Store evidence and close change]
    J -->|No| L[Mitigate, remediate, or restore]
    L --> M[Record outcome and update code]
    M --> K
```

### Step 1: Create a Scoped Change

The change request must state rationale, environment, affected resources, expected impact, and success criteria. For example, scaling database storage should include load forecasts, desired headroom, cost bounds, and post-change verification criteria.

If the change stems from an incident, link it to the incident record or corrective action. If it addresses a security requirement, state the control to satisfy and confirming evidence.

### Step 2: Check Syntax and Validity

Run formatters, validators, and static checks suited to the toolchain. With Terraform, common commands include:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

These are examples for a Terraform project; flags and initialization steps must match the actual tool version, providers, and repository structure. These checks do not replace evaluating permissions, security, resource impact, or plans in the target environment.

### Step 3: Generate a Plan and Read the Impact

The plan shows what resources the tool intends to create, update, replace, or delete. Reviewers must check for destructive or replacement changes, permission changes, public exposure, routing, quotas, encryption, backups, or retention changes.

Never approve solely because a plan reports no errors. A syntactically valid plan can still expose a database to the Internet, delete a volume, downgrade encryption, or break network connectivity via routing changes. Sensitive changes must be evaluated against design criteria and operational requirements.

### Step 4: Approve and Apply the Exact Artifact

Once a plan is reviewed, the pipeline should apply the exact commit and approved plan as supported by the tool. If source code changes after generating a plan, generate and review a new plan. Avoid manual edits during the apply step without a diff and audit trail.

Production apply permissions should be restricted to the pipeline or authorized identities with audit logging and appropriate time bounds. Approvers must know the target environment and scope of affected resources.

### Step 5: Post-Apply Verification

Verify resource state, connectivity, permissions, telemetry, alerts, and affected service flows. For changes affecting load or availability, observe SLI/SLOs and resource metrics over an appropriate window. For network or access changes, verify both permitted paths and paths that must remain blocked.

Close the change once evidence shows the desired state is applied and the service continues to meet criteria. Retain the pipeline run, plan artifact, commit SHA, environment, test results, and any open exceptions.

## 5. Managing State and Actual Infrastructure Status

Many IaC tools store state to map definitions in code to live resources. State can contain resource IDs, configuration attributes, and sometimes sensitive data. Consequently, state is critical data that must be intentionally protected and managed.

### 5.1. Requirements for State Backends

For shared or production environments, a remote backend is typically needed with:

- Access controls scoped by environment and role.
- Encryption in transit and at rest.
- Versioning or policy-compliant state recovery mechanisms.
- Locking or equivalent mechanisms to prevent concurrent state writes.
- Audit logging for reads, writes, and permission changes.
- Tested backups and recovery procedures.
- Retention and deletion policies aligned with data requirements.

Local state files should not be committed to Git. If state is leaked, overwritten, or out of sync, the tool can lose track of mappings between code and resources. Never edit state manually without understanding the impact and holding a safe backup.

### 5.2. Locking and Concurrent Operations

Locking prevents multiple processes from modifying the same state during an apply. If a pipeline is interrupted and a lock remains, verify that the old process has terminated and state is no longer being written before releasing the lock. Never clear a lock merely to unblock a pipeline; forced unlocks can cause inconsistent state or overlapping changes.

Organizations must define who is authorized to clear stuck locks, the verification procedure, and how the event is logged. Pipelines should enforce timeouts and clear error reporting so on-call responders know when to escalate.

### 5.3. Drift: Code and Live Infrastructure No Longer Match

Configuration drift occurs when actual state differs from the managed definition. Causes include manual edits, out-of-band changes, platform automation, provider default changes, or resources managed by external systems.

For example, code specifies that a database accepts connections only from the application subnet, while an emergency change added a rule allowing a broader IP range. If drift goes undetected, the team can misjudge attack surface and availability.

A drift handling workflow should include:

1. Detection via plan refresh, drift detection, or periodic configuration checks.
2. Classifying whether the change is valid, emergency, unintended, or system-managed.
3. Assessing impact on security, capacity, cost, SLI/SLOs, and recoverability.
4. Choosing remediation: update code to reflect an approved change, or restore infrastructure to desired state.
5. Reviewing and applying changes through the standard workflow; avoid untracked direct edits to code or infrastructure.
6. Recording root cause, owner, timestamp, and evidence confirming drift is resolved.

Not every discrepancy should be overwritten automatically. Some attributes are managed by other services or platforms; establish ownership before running commands that modify resources. Automated drift remediation should be enabled only for well-understood, tested scopes with recovery capability.

## 6. Managing Environments and Promoting Changes Safely

Development, staging, and production serve different purposes but should share common configuration templates and deployment rules. The goal is to test changes in lower-risk environments before applying them to production while preserving necessary differences in scale, data, permissions, and availability.

### 6.1. Maintaining Intentional Configuration Consistency

Use shared modules with environment-specific parameters. Differences such as machine size, replica count, retention, or deployment region must be declared explicitly, justified, and reviewed. Avoid maintaining hidden production settings that exist only in a console.

Staging need not match production in every aspect, but must be similar enough to test critical assumptions. If production spans multiple zones while staging uses a single zone, failover tests in staging do not prove multi-zone resilience in production.

### 6.2. Promoting the Same Version

Changes should be validated and promoted by specific commit or version. Avoid manually copying files from staging to production and editing them directly. When production needs different parameters, use environment variables or separately managed configuration that still passes through review.

For high-risk changes, roll out by region, resource group, or wave. After each wave, verify health and stop conditions before proceeding. This limits blast radius when issues emerge, though intermediate states and completion/halt procedures must be clearly defined.

### 6.3. Separating Permissions Across Environments

Development credentials and permissions should not be able to modify production unless strictly required. Production pipelines should use dedicated identities, least privilege, and appropriate approvals. Code reviewers do not necessarily need read access to production secrets or state.

Check:

- Who has read and write access to each environment's state.
- Who can plan, approve, and apply production changes.
- Whether pipelines use short-lived workload identities or secure authentication.
- Whether sensitive actions generate audit logs traceable to commits/change records.
- Whether processes exist to revoke access when people or teams change roles.

## 7. Testing and Policy for IaC

IaC testing requires multiple layers because errors can hide in syntax, module logic, provider compatibility, security policies, or interactions with existing resources.

### 7.1. Testing Layers

| Testing layer | Goal | Examples |
|---|---|---|
| Format and syntax | Consistent, parseable code | Formatter, parser, validator |
| Module/unit tests | Verify inputs, outputs, and configuration generation logic | Check default values, required variables, and naming |
| Plan review | Inspect resources that will change | Detect destroy/replace, route or permission changes |
| Policy as Code | Enforce organizational guardrails | Block public storage, overly broad permissions, or missing encryption |
| Security scan | Find dangerous configurations and common flaws | Check IAM, network exposure, secrets, and image policies |
| Integration test | Test interactions between modules and services | Spin up ephemeral environment, verify connectivity and permissions |
| Post-apply validation | Confirm actual outcome | Verify endpoints, routes, logs, metrics, and resource state |

Not every change needs identical testing depth. Testing must match scope and risk. Updating a label may need only validation and review; changing networking, IAM, databases, or production regions requires deeper checks.

### 7.2. Enforceable Guardrails

Policy as Code turns organizational requirements into automated checks. For instance, pipelines can block:

- Storage containing sensitive data without encryption enabled.
- Security groups exposing administrative ports to the entire Internet.
- Workloads granted account-wide admin rights when read-only access to one resource suffices.
- Production databases lacking required backups or retention.
- Production resources missing mandatory owner, environment, or cost-center tags.
- Resources exceeding quotas or configured outside approved regions.

Policies need owners, scopes, exception handling, and helpful error messages. If policies are overly broad or inaccurate, teams may look for workarounds instead of fixing real issues. Exceptions require an approver, rationale, expiration date, and compensating controls.

### 7.3. Illustrative Pipeline

```yaml
name: infrastructure-change
on:
  pull_request:
    paths:
      - "infrastructure/**"

jobs:
  validate:
    steps:
      - checkout: source
      - run: terraform fmt -check -recursive
      - run: terraform init -backend=false
      - run: terraform validate
      - run: run-iac-policy-checks
      - run: run-iac-security-scan

  plan:
    needs: validate
    steps:
      - checkout: reviewed-commit
      - run: terraform init
      - run: terraform plan -out=approved-change.plan
      - publish: approved-change.plan

  apply-production:
    needs: plan
    environment: production-approval
    steps:
      - checkout: same-reviewed-commit
      - download: approved-change.plan
      - run: terraform apply approved-change.plan
      - run: verify-infrastructure-and-service-health
```

This is a pseudo-workflow illustrating control gates, not a runnable configuration for a specific CI/CD platform. Actual syntax, artifact management, environment approvals, permissions, and state handling must follow the chosen tooling. Plan artifacts can contain sensitive information and must be protected, download-restricted, and retained only for an appropriate period.

## 8. Rollback, Recovery, and Irreversible Changes

Retaining code history reveals prior states, yet not every infrastructure change can be rolled back by reverting a commit. Some operations have impacts that cannot be simply reversed:

- Deleting databases, volumes, or objects containing data.
- Changing schemas or data formats.
- Revoking keys, replacing certificates, or rotating secrets so older workloads can no longer authenticate.
- Changing CIDRs, routes, or DNS in ways that drop connectivity to running resources.
- Downgrading service versions that are incompatible with new state or data.

Therefore, change plans must distinguish:

- **Code revert:** returning repository definitions to an earlier commit. This changes only the source description; it still requires planning and review before applying.
- **Configuration recovery:** applying a known-good definition to return resources to an earlier state, if safe and compatible.
- **Data restore:** recovering from backups or snapshots within agreed RPO/RTO.
- **Roll-forward:** creating a new change to fix state when reverting to an earlier version is unsafe or infeasible.

Before high-risk changes, identify which resources could be replaced or deleted, confirm backups exist and are tested, designate who can halt the operation, define recovery verification, and assess impact on dependent services. If no adequate recovery plan exists, split or defer the change until controls are in place.

## 9. Retaining Evidence and Linking Change History to Readiness

In an Operational Readiness Review, the team must demonstrate that production configuration can be understood, reproduced, and controlled. An IaC evidence package can include:

| Evidence | Details to verify | Typically appropriate owner |
|---|---|---|
| Repository and module map | Where code lives, resource scope, and modules used | Platform or Infrastructure Owner |
| Commits and pull requests | Rationale, diffs, reviewers, approvals, and linked tickets | Proposer and reviewers |
| Pipeline runs | Applied commit, environment, validation/plan/apply results | CI/CD or Platform Owner |
| Plans and artifacts | Created/modified/deleted resources, impact, and plan version | Infrastructure Owner |
| State backend | Access controls, encryption, locking, versioning, and backups | Platform Owner |
| Drift reports | Detected differences, classification, and resolution | Resource owner |
| Policy and security checks | Guardrail results, exceptions, and expiration dates | Security and Platform |
| Post-apply verification | Resource state, connectivity, telemetry, and SLI/SLOs | Operations with service owner |
| Runbooks and recovery plans | Handling apply failures, drift, lost state, or disruptive changes | Operations, Platform, and Development |

Each piece of evidence should record timestamp, version, environment, owner, and a link to the authoritative source. Screenshots or copied log snippets do not replace underlying sources if reviewers need to re-verify. Artifacts containing sensitive state or plans require proper access controls and retention.

### Operational Readiness Criteria for IaC

Before accepting a service, ORR can use these questions:

- [ ] Production resources in the service scope are managed in a repository or have clear exception records.
- [ ] Owners exist for repositories, modules, state backends, and each critical resource group.
- [ ] Changes are reviewed and have an approval trail before production apply, except under separately defined emergency procedures.
- [ ] Pipelines run syntax, policy, security, and plan checks proportional to risk.
- [ ] Production apply permissions are restricted, auditable, and use appropriate identities.
- [ ] State is encrypted, access-controlled, locked, and has tested recovery capability.
- [ ] Drift is detected, classified, and governed by a handling process.
- [ ] Secrets do not reside in repositories, logs, or unprotected artifacts.
- [ ] Environments are configured via controlled modules and parameters; key differences are documented.
- [ ] Recovery plans exist for destructive or irreversible changes.
- [ ] Apply outcomes are verified via telemetry and service health checks.
- [ ] Runbooks cover handling failed pipelines, state locks, drift, and unplanned production changes.

If a criterion is not met, record impact, owner, mitigation, and target completion date. Do not mark readiness as met merely because IaC code is committed; verify that pipelines, permissions, state, and live status are all under control.

## 10. Example: Changing a Network Rule for the Checkout Service

Suppose the checkout service needs to allow a new worker to connect to the production database. Development proposes the change, while networking and database permissions are managed by the platform team.

**Proposal:** a ticket describes the worker, port, connection source, business reason, required timeframe, and verification method. Development provides evidence of the application flow and expected source addresses. Platform identifies where to configure the rule and network limits. Security reviews access rights, source scope, and least privilege. Operations evaluates impact on production connections, dashboards, and runbooks.

**Review:** the pull request adds only the rule for the specified source range, linked to the ticket and owner. The pipeline runs format, validate, policy checks, and plan. Reviewers verify the plan opens no extra ports and deletes no existing rules. The change is approved per the production workflow.

**Apply:** the pipeline applies the exact reviewed commit. The run outcome is saved alongside the plan, commit SHA, and change ID. Platform verifies the live rule; Development confirms the worker connects and handles errors properly; Operations monitors connection metrics, database errors, and checkout SLIs.

**If issues occur:** if abnormal connections spike connection count or hurt latency, the incident commander coordinates the teams. The team can throttle the worker, disable the feature, or modify the rule through an appropriately reviewed emergency pull request. Once stable, any direct changes must be reconciled against IaC, brought back into the repository, and verified for drift.

**Change closure evidence:** archive the ticket, pull request, approvals, plan, pipeline run, post-apply verification, and runbook updates if needed. This lets operators trace related network changes during future incidents instead of relying on operator memory.

## 11. Common Mistakes

- **Storing code without governing how it is applied:** the repository may look right while production is modified manually. Link commits, plans, applies, and post-deployment checks.
- **Allowing unrecorded direct changes:** accumulated drift causes code to no longer reflect infrastructure. Emergency edits must be recorded and synced back to IaC afterward.
- **Sharing state or overly broad credentials:** an issue in one environment can impact another. Separate permissions and state scopes by management boundary.
- **Committing state or secrets to Git:** exposes sensitive data and leaves long-lived copies in history. Use proper backends and secret managers.
- **Applying stale plans after code has changed:** the artifact no longer represents the reviewed diff. Generate a new plan when commits or input conditions change.
- **Assuming reverting a commit always restores infrastructure:** data deletion, migrations, and dependency changes may be irreversible. Build resource-specific recovery plans.
- **Ignoring destructive impacts:** a valid plan can still delete critical resources. Reviewers must inspect replace/destroy operations carefully.
- **Auto-remediating all drift:** can overwrite valid changes or interfere with resources managed by another system. Classify and confirm ownership before remediating.
- **Treating staging as identical to production:** test environments may lack zones, quotas, data, or live permissions. State limits of test evidence clearly.
- **Neglecting IaC pipeline health:** broken pipelines, unavailable state backends, or expired artifacts can block recovery and emergency changes.

Infrastructure as Code delivers value when definitions, history, execution permissions, and production state are connected. Every change needs a rationale, owner, review, plan, approval, apply outcome, and post-deployment verification. When those trails are maintained, operations teams can understand the infrastructure's current state, evaluate change impact, and make readiness decisions grounded in verifiable evidence.
