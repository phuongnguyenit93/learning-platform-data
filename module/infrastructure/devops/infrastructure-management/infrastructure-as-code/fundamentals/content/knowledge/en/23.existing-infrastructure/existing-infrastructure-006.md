# Breaking Down Adoption Scope by Risk and Dependencies

When an organization begins managing existing infrastructure with Infrastructure as Code (IaC), bringing all resources in at once often creates significant risk. The system may include shared networks, production databases, application servers, DNS, IAM, storage, and multiple services operated by different teams. A small change in a foundational component can affect many consumers; an unexplained discrepancy can cause a plan to propose replacing or deleting resources actively serving users.

Therefore, adopting existing infrastructure should be broken down into small scopes with clear boundaries, ordered by risk level and dependency relationships. Each scope needs its own owner, goal, resource set, state, verification criteria, and completion criteria. This approach helps the team learn the system's actual behavior, control impact, and gradually expand management coverage.

In the `DEVOPS_IAC_FUNDAMENTALS` module, adopting brownfield infrastructure requires preserving live running resources while building code that describes the desired state. This article focuses on decomposing scope, assessing risk/dependencies, selecting adoption order, importing resources, and controlling each stage.

## 1. Why Should You Not Adopt Everything at Once?

Existing infrastructure was often built over multiple periods using different tools. Some resources were created manually, some are managed by legacy scripts or pipelines, and some are already managed by IaC in other repositories/states. Actual configuration may differ from initial documentation or design.

If you import or refactor everything in one batch, the team may encounter:

- inability to accurately identify the owner and consumers of each resource;
- missed dependencies across accounts, networks, DNS, IAM, and applications;
- massive plans that are hard to review and hide dangerous changes;
- a state holding resources with vastly different lifecycles and risk levels;
- a single configuration mistake simultaneously impacting multiple services;
- difficulty isolating root causes when import, refresh, or apply fails;
- prolonged change freezes that are difficult to coordinate with operations teams.

Breaking down scope reduces the number of moving parts in each adoption step. Teams can start with a low-risk set of resources, validate the import and plan-review workflow, and then expand once evidence proves the process is safe.

## 2. Defining Adoption Scope

An adoption scope is the group of resources brought under IaC management in a given phase. Boundaries must be small enough to verify while encompassing the components needed to describe a meaningful unit of infrastructure.

You can partition by:

- **Service or business domain:** such as payments, reporting, identity, or observability.
- **Environment:** development, test, staging, and production.
- **Architectural layer:** network foundation, shared services, compute, databases, or application edge.
- **Lifecycle:** ephemeral resources, long-lived resources, resources holding retained data.
- **Ownership:** one operations team or one clearly accountable unit.
- **State boundary:** a group of resources that can be managed and modified in the same state without creating excessive coupling.

Do not partition solely by resource count or existing folders. Two resources with only a few lines of configuration can still carry massive impact if they are a shared DNS zone or IAM role. Conversely, a group of many identical servers in a test environment may be low-risk if they have an independent lifecycle.

### Criteria for a Good Scope

An adoption scope should have:

1. An owner who can confirm purpose and impact.
2. A sufficiently accurate list of resources and identifiers.
3. Identified input and output dependencies.
4. Clear state isolation and access control.
5. Plans that can be reviewed without understanding the entire system.
6. Feasible rollback or recovery conditions.
7. Verifiable completion criteria.

If the owner or critical dependencies cannot be identified, narrow the scope or finish discovery before importing.

## 3. Assessing Risk Before Choosing Order

Not all resources carry the same risk. Before adopting, evaluate the likelihood of incidents and the impact of mistakes.

### Risk Factors

| Factor | Assessment Question | High-Risk Indicator |
|---|---|---|
| Criticality | Which services does the resource affect? | Production-critical, affects multiple services |
| Data | Does it hold critical or sensitive data? | Databases, object storage, encryption keys |
| Replaceability | Can it be recreated without losing state? | Hard-to-preserve IDs, irreplaceable data |
| Access scope | Who can modify or access it? | IAM, network boundaries, public endpoints |
| Dependencies | How many consumers use it? | Shared networks, DNS, identity, routing |
| Observability | Are inventory, logs, and monitoring sufficient? | Unclear owner or missing audit trail |
| Recoverability | Are backups and restore procedures tested? | Unverified backups, strict RTO/RPO |
| Complexity | Are provider/API or config details specialized? | Multiple providers, multiple states, external dependencies |

A low/medium/high scale can be used for classification. If an organization uses numeric scoring, define clear criteria and thresholds; avoid creating a single aggregate score where data or security factors are masked by less critical factors.

### Adoption Risk Differs from Operational Risk

A production resource may operate stably yet still carry high risk when brought into state for the first time. Importing the wrong ID or writing mismatched configuration can cause the next plan to propose modifications. Therefore, assess separately:

- risk of the resource itself in operations;
- risk of discovery/import operations;
- risk of configuration changes after importing;
- risk during ownership transfer between tools or teams.

Successful adoption does not require modifying resources immediately. An initial phase can strictly import and prove the plan contains no unexpected changes.

## 4. Mapping Dependencies Before Partitioning Scope

Dependencies dictate adoption order. If an application depends on subnets, DNS, IAM roles, and a database, understand these relationships before deciding which part belongs in which state.

### Sources of Dependency Information

- Existing IaC code and currently used states.
- Cloud resource graphs, APIs, and inventories.
- VPCs/VNets, subnets, route tables, firewalls, and security groups.
- DNS records, load balancers, certificates, and endpoints.
- IAM roles, policies, trust relationships, and service identities.
- Monitoring, backups, schedulers, and automation.
- Application configurations, connection strings, and deployment manifests.
- Confirmation discussions with service owners and operations teams.

No single source is guaranteed to capture every relationship. For instance, `terraform graph` only displays dependencies within the current configuration; it has no knowledge of external applications outside the repository using an IP or DNS name.

### Classifying Relationships

| Relationship Type | Example | Impact on Adoption Plan |
|---|---|---|
| Foundational dependency | VM needs subnet and routes | Understand or adopt network foundation first |
| Service dependency | API needs database endpoint | Confirm consumers and change schedules |
| Identity dependency | Workload needs IAM role | Control permissions and trust policies separately |
| Data dependency | Backups need encryption key | Do not separate key from data lifecycle |
| Operational dependency | Alerts and schedulers reference resource IDs | Update together or establish stable interfaces |
| External-to-IaC dependency | Other systems use DNS/IP | Confirm via inventory, logs, and owners |

### Determining Order from the Dependency Graph

Typically, foundational layers such as accounts, networking, identity, and shared services have many consumers. They can be discovered and managed early, but due to their wide blast radius, actual changes require strict control. Independent workloads can be adopted later per service.

Do not interpret "adopt first" as "modify first." A foundational component can be imported and verified without applying any configuration changes. Execution order should be determined specifically by dependencies and risk.

## 5. Building a Priority Matrix

A priority matrix helps the team decide which scopes can be adopted early and which require additional discovery or approval.

| Scope Group | Typical Risk | Dependencies | Approach |
|---|---|---|---|
| Reproducible dev resources | Low | Few | Pilot to test discovery/import workflow |
| Independent test workloads | Low to medium | Moderate | Adopt per service and verify plans |
| Shared monitoring/logging | Medium | Many consumers | Inventory and confirm owner/retention first |
| Network foundation | High | Very many consumers | Deep discovery, split subnet/routing/security scopes, restrict changes |
| IAM and trust policies | High | Many workloads | Split by role/domain, review permissions and assume-role paths |
| Production databases | Very high | Applications, backups, keys, monitoring | Import without changes first; verify backup/restore and owner |
| DNS or shared edge | High | Many external services | Split zones/records by owner, control TTL and cutover |

This matrix is a starting point, not a rigid sequence for every system. For instance, network foundation may require discovery before databases because databases depend on networking; yet importing a database might involve fewer changes and happen earlier in its own state if its owner and dependencies are clear. Use dependencies to set technical order and risk to set control rigor.

## 6. Partitioning Scope into Phases

An adoption roadmap typically consists of multiple phases with distinct exit criteria.

### Phase 1: Discovery and Inventory

The goal is knowing what exists and who is responsible.

- Collect IDs, resource types, accounts, regions, tags, and owners.
- Identify which resources are already managed by IaC in other states.
- Map dependencies and consumers.
- Record actual configurations, data, and retention requirements.
- Classify risk, replaceability, and observability.

At this phase, no import or apply is needed. The output is a resource list with clear origins and scopes.

### Phase 2: Low-Risk Pilot

Select a small group with a clear owner, few dependencies, and recoverability—for example, development resources or an independent monitoring group.

- Write configuration accurately describing current resources.
- Prepare a dedicated backend/state.
- Import resources into the right addresses.
- Run `plan` and verify no unexpected changes.
- Test review, backup, and discrepancy-handling workflows.

The pilot tests how the team organizes code and runs imports before applying them to critical resources.

### Phase 3: Shared Foundation

Adopt shared components such as networking, DNS, IAM, or logging by owned domain. Because these components have many consumers, partition along management boundaries and confirm dependencies outside IaC.

Prioritize importing and managing current state first. Any configuration changes need a separate plan, thorough review, and deployment schedules agreed upon by consumers.

### Phase 4: Workloads and Data Services

Adopt each application or data service. Clearly identify owners for databases, storage, compute, secrets, and identity. For production databases, check backups, restore, retention, and how the provider handles attributes that can trigger replacement.

### Phase 5: Expansion and Standardization

Once initial scopes stabilize, expand to other environments, standardize modules and policies, eliminate duplicate configurations, and establish drift detection. Do not merge all states into a single state merely to reduce file counts.

## 7. Defining State and Ownership Boundaries

Partitioning adoption scope must align with state and owner boundaries. One state should manage a set of resources with compatible lifecycles and change permissions.

Principles:

- One physical resource should have only one primary managing IaC state/owner.
- Never import a resource already managed by another state without an ownership transfer process.
- Split states when resource groups have markedly different owners, permissions, change cadences, or risk levels.
- Keep dependent resources together when they usually change together and share an owner.
- Use outputs or stable configuration interfaces to pass data between states.
- Do not split states so finely that it creates a web of dependencies and hard-to-operate orchestration.

Reference directory structure example:

```text
infrastructure/
  foundation/
    network/
    identity/
    dns/
  services/
    payments/
    reporting/
  data/
    payments-database/
    reporting-storage/
```

This is a logical organization; backend keys and state boundaries must be determined by actual ownership and lifecycle. Sharing the same folder does not necessarily mean sharing one state, nor should one state be modified by multiple teams without coordination processes.

## 8. Importing in Small Scopes

After selecting a scope, map real resources to resource addresses in configuration. Terraform supports `import` blocks (Terraform 1.5 and later) and the `terraform import` command.

Example importing an existing security group:

```hcl
import {
  to = aws_security_group.application
  id = "sg-0123456789abcdef0"
}
```

The corresponding resource block must be declared with appropriate configuration. Then run `plan` to see how Terraform recognizes the resource and what changes it proposes.

```shell
terraform plan
```

The goal of the first post-import plan is understanding discrepancies between configuration and reality. If the plan proposes changes, classify them:

- HCL configuration does not yet reflect actual attributes;
- attributes generated by the provider or unmanageable;
- drift from changes outside IaC;
- provider defaults or schema differing from assumptions;
- changes that are genuinely required and approved.

Do not apply merely to clear diffs in the plan. Update the code to reflect confirmed desired state or plan a separate change.

### Importing Does Not Write Complete Configuration

Importing creates a link in state. It does not design modules, verify owners, or decide desired values for every attribute. Resource configurations still need to be written, reviewed, and compared against real infrastructure.

## 9. Managing Drift During Adoption

Drift is the difference between desired configuration, state, and actual resources. When adopting existing infrastructure, drift commonly arises from manual changes, other automation, or outdated documentation.

Not every discrepancy is an error. Some attributes are managed by the provider or self-adjusted by services; some changes are intentional exceptions. Classify before deciding to remediate.

### Classifying Drift

| Type | Example | Handling Approach |
|---|---|---|
| Unintended drift | Firewall opened manually | Assess impact; restore via IaC after review |
| Valid difference | Cloud-generated attribute | Use computed/optional attributes per schema; do not force values |
| Approved change | Temporary scaling for an incident | Update code or record exception expiration |
| Provider discrepancy | Default or schema changed after version upgrade | Verify provider version and upgrade separately |
| Resource changed owner | Transferred to another team/tool | Transfer ownership and state per workflow |

A `refresh-only` plan helps inspect changes the provider reads from infrastructure. However, a `refresh-only` apply updates state to reflect reality; it does not bring infrastructure to the desired configuration. Use it only after classifying drift and deciding which state should be recorded.

## 10. Protecting High-Risk Resources During Adoption

Some resources require special guardrails because mistaken imports or edits can cause data loss or major outages.

### Databases and Storage

- Confirm data owner, retention, and regulatory requirements.
- Check snapshots, backups, and test restores.
- Carefully inspect attributes that can trigger replacement or data deletion.
- Enable deletion protection or appropriate lifecycle guardrails.
- Never change encryption keys, retention, or replication in the same import batch without separate evaluation.

### Networking and DNS

- Identify consumers, routes, peering, firewalls, and endpoints outside IaC.
- Check impact across multiple services and regions.
- Review TTL, propagation, and cutover timing.
- Never change CIDRs, IPs, or DNS targets simply to make configuration look consistent.

### IAM and Secrets

- Identify principals and workloads using roles/policies.
- Never rotate or replace secrets in the same adoption change without a separate plan.
- Review trust policies and broad permissions before importing.
- Keep secrets in a secret manager; avoid writing secret values into HCL, state artifacts, or unprotected logs.

### `prevent_destroy` and Deletion Protection

`prevent_destroy` can block destruction plans while the lifecycle rule remains in configuration. However, if the resource block is removed from code, that rule no longer takes effect. Combine it with platform-level deletion protection, IAM, policies, and approvals. For critical resources, never rely on a single guardrail.

## 11. Control Workflow for Each Adoption Scope

Each scope should pass through the same repeatable workflow:

1. **Scope:** define resource list, owner, environment, and target state.
2. **Discover:** collect IDs, actual attributes, consumers, and dependencies.
3. **Risk review:** assess data, criticality, permissions, replaceability, and recoverability.
4. **Prepare:** write configuration, backend/state, and import mapping; lock required dependencies.
5. **Import:** link existing resources to exact state addresses.
6. **Plan:** run plan without applying; inspect create/update/replace/destroy and drift.
7. **Reconcile:** adjust code or import mapping to reflect owner-confirmed desired state.
8. **Approve:** obtain sign-off from owners and authorized approvers for needed changes.
9. **Apply:** execute only approved changes; if the goal is strictly adoption, the plan should contain no unexpected operations.
10. **Verify:** validate state, resource IDs, consumers, monitoring, and backups.
11. **Handover:** update inventory, ownership, runbooks, and operational procedures.

Each scope needs stop criteria. If an unowned resource, unverified dependency, or unexpected destructive action in the plan is discovered, pause that scope and resolve it before expanding.

## 12. Measuring Progress and Readiness

Do not measure progress solely by the count of imported resources. A scope is only well-adopted when owner, state, configuration, and operational procedures are all clear.

Trackable metrics include:

- percentage of in-scope resources with verified owners and IDs;
- percentage of critical dependencies mapped;
- percentage of resources imported cleanly without unexpected changes;
- number of plans with destroy/replace requiring investigation;
- number of drift items without an owner or disposition decision;
- percentage of backups tested for restore;
- number of states with proper access controls and locking;
- number of deployment workflows enforcing review, approval, and concurrency controls;
- number of active security exceptions and their expiration dates.

A scope with many resources lacking clear owners or dependencies should not be considered complete. Quality of ownership and operability matter more than import volume.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Importing entire infrastructure in one batch | Huge plans, hard to review and isolate errors | Partition by owner, dependencies, and risk level |
| Partitioning by existing folders without understanding ownership | One state may hold resources with conflicting lifecycles | Establish owner and state boundaries first |
| Choosing low-line-count resources as a pilot despite heavy dependencies | Pilot can have wide blast radius | Pick low-dependency, recoverable scopes |
| Importing without checking resource IDs | May bind to the wrong similarly named resource | Verify ID, account, region, and owner |
| Applying immediately after import | May replace or alter running resources | Review plan and reconcile configuration first |
| Inspecting dependencies only inside one root module | Misses consumers outside repository/state | Combine inventory, cloud graphs, and owner confirmation |
| Multiple states managing one resource | States and pipelines can conflict | Single primary managing owner/state; others consume outputs |
| Treating all drift as errors to overwrite | May break valid changes or cause outages | Classify drift and review before editing |
| No backup/restore testing | Unknown whether recovery is possible after mistakes | Test restores before adopting critical scopes |
| Measuring progress by imported resource count | Masks ownership and operational risks | Measure against per-scope completion criteria |

## 14. Recommended Practice Workflow

When adopting a live cloud system, you can execute:

1. Build an inventory and verify the owner of each resource.
2. Gather dependency graphs both inside and outside IaC.
3. Classify risks by data, criticality, replaceability, permissions, and recoverability.
4. Partition into scopes with clear state boundaries and ownership.
5. Select a small, low-dependency pilot to test importing and review workflows.
6. Adopt foundational layers and workloads in verified dependency order.
7. For each scope, import and run `plan` to identify drift; do not apply before understanding diffs.
8. Protect databases, networking, IAM, and storage with appropriate approvals, backups, and guardrails.
9. Verify state, resources, consumers, and operations before moving to the next scope.
10. Standardize modules, policies, monitoring, and runbooks once scopes stabilize.

## 15. Self-Check

An existing system includes a shared VPC, a production database, three applications, and a group of development servers. Answer:

- Which components should discovery start with, and why?
- Is the development server group eligible as a pilot? What needs verification?
- Which consumers does the VPC have beyond the three known applications?
- What owner, backup, retention, and guardrails does the production database require before importing?
- Which resources belong in separate states, and who are the owners?
- If the post-import plan proposes replacing the database, what must the team do before applying?
- How should drift caused by another team modifying a security group be handled?
- What criteria prove a scope is adopted and ready to advance to the next phase?

Adopting existing infrastructure is a step-by-step process of building management authority. By partitioning scopes according to ownership, risk, and dependencies, teams can import resources without disrupting services, clearly understand drift, and expand IaC along a verifiable roadmap.
