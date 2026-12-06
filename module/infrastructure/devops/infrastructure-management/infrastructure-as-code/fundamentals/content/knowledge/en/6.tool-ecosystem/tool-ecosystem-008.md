# Tool Evaluation Criteria by Platform, Team, and Governance Requirements

An Infrastructure as Code (IaC) tool may be rich in features yet still fail to fit a specific organization. The tool must support the platforms in use, match the team's skills, integrate with development workflows, and satisfy requirements for security, change control, auditing, and long-term operations. Selecting a tool solely based on popularity or feature count easily leads to high operational overhead and hard-to-maintain processes.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC helps describe desired infrastructure state and manage dependencies, state, and configuration drift to reproduce environments consistently. Therefore, tool evaluation must examine the full lifecycle: authoring and validating configurations, planning changes, provisioning, tracking state, handling drift, managing secrets, and integrating securely into CI/CD.

## Start from Requirements Rather Than Tool Names

Before listing tools, define the problem the organization needs to solve. For instance, one team may need to automate creating networks and virtual machines on a single cloud; another needs to manage multiple clouds and data centers simultaneously; another needs change control through approval workflows and audit evidence retention.

An initial set of questions should clarify:

- **Infrastructure scope:** which clouds, on-premises platforms, Kubernetes, network devices, or SaaS services are managed?
- **Lifecycle scope:** only provisioning new resources, or also importing existing resources, updating, replacing, deleting, and recovering?
- **Scale:** how many accounts, projects, subscriptions, regions, environments, teams, and resources exist?
- **Organizational model:** does one team own all infrastructure, or do multiple teams manage different parts?
- **Execution model:** run from personal laptops, self-managed servers, CI/CD runners, or a centralized execution platform?
- **Governance constraints:** what pre-apply approvals, separation of duties, history retention, auditing, data residency, or compliance evidence are needed?
- **Current capabilities:** which declarative languages, programming languages, shells, YAML, or configuration management tools does the team already know?

The output of this step is a verifiable set of requirements split into mandatory requirements and nice-to-have requirements. This helps eliminate tools early that fail platform or governance conditions.

## Core Evaluation Criteria Groups

### 1. Platform and Resource Coverage

This is usually the first gate. A tool is useful only when it can manage the actual objects needed and adequately supports their attributes, lifecycle operations, and state reading.

Verify:

- Do providers or integrations support the cloud, services, API versions, and resource types in use?
- Can resources be created, read, updated, replaced, and deleted as required?
- Does it support importing existing resources into management?
- Can it access new platform features on the timeline the organization needs?
- Does it support hybrid, multi-account, or multi-region environments if required by the architecture?
- When a provider lacks a feature, is there a supported and maintainable extension mechanism?

Do not merely check a list of service names. Pick several representative resources with realistic attributes and relationships, then verify the tool can manage them completely. A provider having a resource of the same name that lacks critical properties or fails to support safe updates may still be unsuitable.

### 2. Description Model and Reusability

The language and configuration model directly affect how the team designs, reads, and reviews infrastructure.

Questions to evaluate:

- Does the tool use a declarative model, an imperative model, or a combination?
- Are configurations written in a DSL, YAML/JSON, or a familiar programming language?
- Does it support variables, data types, conditionals, loops, and reusable modules or components?
- Can dependency relationships be expressed without manually managing command order?
- Are configurations easy to read in pull requests and easy to debug when errors occur?
- Is there a mechanism to package and share internal configurations across teams?

Higher expressiveness is not always better. A programming language offers flexibility yet demands software engineering skills and strict conventions. A declarative DSL can be simpler for common infrastructure patterns, though you must check its limits for specialized logic. Choose the level of flexibility your team can review and maintain.

### 3. State, Drift, and Lifecycle Management

For tools that maintain state, how state is stored and protected heavily impacts workflow reliability.

Verify:

- Is state stored locally or remotely? Does the remote backend meet storage, encryption, and access control requirements?
- Is there state locking or a mechanism to prevent two concurrent applies on the same scope?
- Are version history, backups, and state recovery procedures available?
- Can state be split by environment, team, or resource ownership boundary?
- Does the tool detect out-of-band changes (configuration drift) and help analyze root causes?
- Are there procedures to import resources, move addresses, or transfer resource ownership?
- When resources are replaced or deleted, does the plan clearly show the impact?

State is not just an auxiliary file. It is part of the mechanism binding configuration addresses to real resources. Losing state, overwriting state, or having multiple states manage one object can corrupt plans and cause dangerous changes. A suitable tool must come with state operations suited to your scale and collaboration model.

### 4. Security and Secret Management

Evaluate security from configuration authoring through execution and output storage:

- Does it integrate with secret managers or secure secret-retrieval mechanisms?
- Does it avoid writing secret values into source code, state, logs, plan artifacts, or outputs?
- Can permissions be separated by environment, workspace, project, and role?
- Does it support workload identities or short-lived authentication instead of long-lived keys?
- Can runner and provider permissions be scoped according to least privilege?
- Are there mechanisms to scan source code, dependencies, providers/plugins, and artifacts before running?
- Does it keep audit trails of who changed, who approved, and who executed?

Do not evaluate solely based on whether a tool supports sensitive variables. Examine how secrets are passed, decrypted, used, temporarily stored, and masked in logs. If state or plans can contain sensitive values, appropriate access controls and retention limits must be enforced.

### 5. Governance and Change Control

In environments with governance requirements, the tool must support verifiable processes:

- Generating plans or previews for review before changing resources.
- Enforcing policies to block non-compliant configurations.
- Separating authoring, approval, and execution permissions where required.
- Requiring dedicated approvals for production or high-risk operations.
- Storing change history, execution results, and audit evidence.
- Supporting exception workflows with named owners and clear expiration dates.

A tool being able to generate a plan does not mean the organization's workflow already has approval enforcement. Examine how the tool, execution platform, Git system, and CI/CD coordinate to ensure approvers review the exact plan that will be applied. If code or inputs change after approval, the old plan may become stale and must be regenerated and re-reviewed.

### 6. Integration with the Development and Operations Ecosystem

IaC is usually part of a broader toolchain. Evaluate integration with:

- Git and pull request platforms for review, branch protection, and versioning.
- CI/CD for running formatting, validation, tests, plans, approvals, and applies.
- Ticketing or change management systems to link changes to approved requests.
- Secret managers, identity providers, and permission management systems.
- Policy-as-code, security scanning, and dependency scanning tools.
- Logging, metrics, tracing, alerting, and incident management systems.
- Application deployment or configuration management tools when part of the same workflow.

Good integration reduces manual steps and creates end-to-end traceability. However, too many plugins, webhooks, or custom glue steps can increase failure points and maintenance burden. Assess both stability and operational cost of integrations.

### 7. Team Capability and Support Model

A tool must suit the people who will design, review, operate, and troubleshoot it.

Consider:

- Does the team already have experience with the language and configuration model?
- Are enough people familiar with state, providers, modules, and recovery procedures?
- Are documentation, examples, and troubleshooting guides thorough?
- Is community, vendor, or internal support available during incidents?
- Will training, certifications, or hiring new skills be required?
- Can the tool be handed over between teams without depending on a single individual?

Learning cost should be counted as part of total cost of ownership. A free tool that is hard to operate can consume more time than a paid service that substantially reduces management overhead. Conversely, a managed platform is not automatically suitable if the organization cannot accept its storage model, access permissions, or terms of service.

### 8. Maturity, Scalability, and Cost

Evaluate both current costs and costs as the system grows:

- Stability of the tool, providers, and APIs.
- Release cadence, compatibility policies, and upgradeability.
- Performance when managing many resources or many teams running in parallel.
- Concurrency limits, quotas, execution times, and state sizes.
- Scalability of runners, backends, and execution platforms.
- Costs for licenses, compute, state storage, support, training, and module maintenance.
- Vendor lock-in risk and future migration costs.

Do not compare license prices alone. Calculate Total Cost of Ownership (TCO), covering initial rollout, day-to-day operations, upgrades, incident handling, and migration if the tool ceases to fit.

## Identifying the Right Tool Category

Not every automation tool solves the same problem. Tools can be categorized by primary role:

| Category | Primary Role | Common Examples |
| --- | --- | --- |
| IaC provisioning | Describing and managing infrastructure resource lifecycles | Terraform, OpenTofu, AWS CloudFormation, Azure Bicep |
| Programming-language IaC | Defining resources with programming languages and abstractions | Pulumi, AWS CDK |
| Configuration management | Configuring OS, packages, and services on machines | Ansible, Puppet, Chef |
| Orchestration/CI/CD | Orchestrating checks, approvals, execution, and releases | GitHub Actions, GitLab CI/CD, Jenkins |
| Kubernetes platform/GitOps | Managing workloads and syncing app state on clusters | Helm, Argo CD, Flux |
| Policy as Code | Checking and enforcing policies on configurations or plans | OPA, Conftest, Sentinel |

Categories can overlap in features, but primary responsibilities differ. For instance, a CI/CD pipeline can invoke Terraform, yet the pipeline itself does not replace Terraform's state and resource model. Helm can deploy Kubernetes workloads, yet it does not automatically replace tools that provision networks or Kubernetes clusters. Determine which tool owns the lifecycle of each resource layer.

## Contextual Comparison of Common Options

The examples below help guide evaluation questions; they are not an absolute ranking.

| Option | Common Suitable Context | Points to Verify |
| --- | --- | --- |
| Terraform | Managing diverse infrastructure via a broad provider ecosystem | Backend/state, state locking, provider versions, plan/apply workflow, and module distribution policy |
| OpenTofu | Wanting a Terraform-like declarative workflow in an open ecosystem | Version, provider, module, and backend compatibility, plus practical migration process |
| AWS CloudFormation | Infrastructure centered on AWS and wanting AWS-native services | Service coverage, stack lifecycle, template sharing, drift detection, and org process integration |
| Azure Bicep | Azure infrastructure prioritizing a native declarative model | Azure Resource Manager scope, modules, deployment scopes, and team capability |
| Pulumi | Teams wanting to model infrastructure with familiar programming languages | State management, project structure, dependencies, abstraction review, and language skills |
| Ansible | Configuring OS, packages, services, and tasks across many machines | Inventory, access permissions, module idempotence, change control, and boundary with IaC provisioning |

An organization can use multiple tools across different layers. What matters is avoiding two tools managing and overwriting the same resource without explicit ownership rules. When coordinating, define boundaries: which tool creates the foundation, which deploys workloads, which configures machines, and what data passes between steps.

## Building a Weighted Evaluation Matrix

After defining mandatory requirements, a scoring matrix can help compare options. The weights below are illustrative; organizations should adjust them based on actual risk and priorities.

| Criterion | Illustrative Weight | Evidence to Collect |
| --- | ---: | --- |
| Platform and resource support | 20% | POC with representative resources, provider completeness |
| State, drift, and lifecycle | 15% | Backend, locking, import, refresh, recovery, and change plans |
| Security and governance | 20% | Access control, secrets, audit logs, policies, and approvals |
| Team fit | 15% | Learning curve, reviewability, existing skill availability |
| Integration and automation | 10% | Connections to Git, CI/CD, ticketing, identity, and observability |
| Scalability and support | 10% | Concurrency, limits, docs, support, and upgrades |
| Total cost of ownership | 10% | Licenses, compute, operations, training, and maintenance |

Each criterion can be scored on a 1–5 scale:

- **1:** fails to meet requirements or requires heavy workarounds.
- **2:** partially meets requirements with significant limitations.
- **3:** meets basic requirements with additional configuration or process.
- **4:** meets requirements well with practical evidence and minor limitations.
- **5:** fully meets requirements, operates stably, and aligns with long-term direction.

The total score can be calculated as:

\[
\text{Total score} = \sum_{i=1}^{n} \left(\text{Weight}_i \times \text{Score}_i\right)
\]

Here weights are expressed as fractions summing to 1. Scores support structured comparison, but they must never mask a failed mandatory condition. If a tool fails security requirements or cannot manage an essential platform, high scores elsewhere do not make it a valid choice.

## Evaluation Example for a Multi-Environment Infrastructure Team

Suppose a DevOps team operates development, staging, and production on AWS with some Kubernetes workloads. The team must manage networking, IAM, databases, and clusters; all production changes must be reviewed via pull request and have audit trails. The team is already familiar with Git, HCL, and CI/CD pipelines.

The evaluation process might proceed as follows:

1. **Define mandatory conditions:** support for required AWS resources, secure remote state, state locking, Git/CI integration, per-environment access control, and plan review before apply.
2. **Shortlist candidates:** select a few IaC provisioning tools capable of meeting requirements and matching existing skills.
3. **Build a realistic POC:** declare a VPC, subnets, IAM roles, a database, and a Kubernetes component; structure environments and modules as intended for operations.
4. **Test the lifecycle:** create new resources, update properties, import an existing resource, simulate drift, replace, and delete in a test environment.
5. **Test collaboration:** have two pipelines request changes to the same state simultaneously to verify locking and concurrency handling.
6. **Test governance:** generate a plan, require approval, change inputs after approval, and check whether the system forces regenerating the plan.
7. **Test failure handling:** interrupt a runner, simulate an API timeout, restore state, and inspect logs/audit trails.
8. **Evaluate cost and operations:** estimate time for training, provider upgrades, module maintenance, and production support.

The POC should record evidence, errors encountered, workarounds, and expected maintenance effort. The best outcome is not just one successful creation, but a workflow that can be reviewed, rerun, recovered, and handed over to others.

## Organizing the Selection Process

A selection process can be organized according to this diagram:

```mermaid
flowchart TD
    A[Gather platform, team, and governance requirements] --> B[Classify mandatory and desired requirements]
    B --> C[Eliminate options failing mandatory criteria]
    C --> D[Create shortlist]
    D --> E[Run realistic scenario POC]
    E --> F[Score and record evidence]
    F --> G[Assess TCO and operational risks]
    G --> H[Select tool and define ownership boundaries]
    H --> I[Controlled pilot and workflow standardization]
```

After selecting a tool, the organization should standardize tool and provider versions, repository structure, module conventions, backend/state setup, execution permissions, plan/apply workflows, testing, and drift handling. Assign a person or team responsible for updating shared modules, reviewing version changes, and supporting pipeline failures.

Tool selection should also be revisited when platforms, scale, regulatory requirements, or team structure change. There is no need to switch tools just because a new product appears, yet periodically verify that the current tool still meets mandatory requirements and keeps a reasonable total cost of ownership.

## Common Mistakes

- **Choosing by popularity:** a popular tool may still lack necessary providers, workflows, or governance capabilities.
- **Testing only creation:** the tool must also support imports, updates, replacements, deletions, drift, and recovery.
- **Evaluating features while ignoring the team:** hard-to-review languages or a lack of operators create single-person dependencies.
- **Neglecting state and access control:** a powerful tool with an insecure backend/state increases operational risk.
- **Confusing pipelines with IaC tools:** CI/CD orchestrates workflows; IaC tools manage resource models and lifecycles.
- **Letting multiple tools own the same resource:** causes overwrites, continuous drift, and conflicting plans.
- **Counting only license cost:** ignores training, module maintenance, upgrades, support, runners, and incident handling.
- **Selecting without testing recovery:** workflows tested only on happy paths lack evidence of fault tolerance.

## Self-Check Exercise

An organization is considering a new IaC tool. The primary platform is Azure, the team has TypeScript experience, production requires approvals and audit logs, and several legacy resources need to be imported under management. Identify:

1. Three mandatory conditions to check before shortlisting a tool.
2. Two POC tests proving the tool can manage existing resources and control production changes.
3. Which costs beyond licenses should be included in TCO.
4. How to divide responsibilities among the IaC tool, CI/CD pipeline, and workload deployment tool.

Hint: start with Azure coverage and import support, then verify state, access control, auditing, and approvals. Run a POC with a representative legacy resource, test generating and approving a plan, then simulate changing an input after approval to see how the workflow responds. Include time for training, building modules, upgrading providers, operating backends, and supporting incidents.

When selecting an IaC tool, evaluate **platforms to manage, realistic team capabilities, and organizational governance requirements** together. Combining mandatory criteria, a weighted matrix, and a realistic lifecycle POC provides a clear basis for selecting, rolling out, and maintaining a tool long-term.
