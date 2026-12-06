# Resource Groups, Management Scope, and Ownership Boundaries

An infrastructure system can contain hundreds of resources: networks, servers, databases, storage, service accounts, load balancers, security rules, and shared services. When describing infrastructure with Infrastructure as Code (IaC), teams need to decide which resources belong together in a group, who has permission to manage them, and what scope changes are allowed to affect.

These three decisions are closely related but not synonymous. **Resource groups** organize related resources. **Management scope** defines where policies, permissions, quotas, and configurations take effect. **Ownership boundaries** determine which team or individual is responsible for a resource and its changes. A good model clarifies all three so infrastructure is easy to locate, easy to control, and able to change independently.

## Distinguishing Resource Groups, Management Scope, and Ownership

### Resource Groups

A resource group is a way of collecting resources around a shared purpose or relationship. Groups can be formed based on application, environment, lifecycle, function, or operational unit. For example, components serving an ordering application in a test environment can be organized into one group for easier deployment, cost tracking, and joint cleanup.

Some cloud platforms provide specifically named objects such as a resource group, project, or stack. On other platforms, a group might simply be a naming convention, tag, IaC code directory, or state organization pattern. Therefore, do not assume every provider has the same kind of group object or the same behavior for deletion, moves, and access control.

### Management Scope

Management scope is the level at which a configuration or rule takes effect. Depending on the platform, a scope may be an entire organization, account, folder, project, subscription, region, resource group, or individual resource.

Configurations commonly attached to a scope include:

- **Access permissions:** who can view, create, modify, or delete resources.
- **Policies:** allowed resource types, allowed regions, encryption requirements, or mandatory security settings.
- **Quotas and budgets:** usage limits, cost alerts, and cost allocation.
- **Observability and auditing:** where logs are sent, monitoring settings, and activity recording scope.

A rule at a higher scope can be inherited down to child scopes. More specific rules at lower levels may supplement or adjust behavior if the platform permits. Verify the inheritance and exception mechanisms of the tools in use; do not assume two resources in the same group automatically receive identical permissions or policies.

### Ownership Boundaries

An ownership boundary defines who is responsible for the lifecycle and desired state of a resource or collection of resources. An owner must be able to answer who proposes changes, who reviews them, who approves them, who operates the resource, who handles incidents, and who is accountable for cost or security risk.

The owner does not necessarily run the pipeline directly. For example, a platform team may operate pipelines that create shared networks, while application teams consume those networks and are responsible for application-specific resources. What must be avoided is having a resource modified by multiple teams without clear decision rules, or having a resource with no team taking responsibility.

| Concept | Core question | Example |
| --- | --- | --- |
| Resource group | Which resources should be organized together? | Components of the orders application in the dev environment |
| Management scope | At what level do permissions or policies take effect? | Mandatory encryption policy applied across an entire project |
| Ownership boundary | Who is responsible for the resource and its changes? | Platform team owns the shared network; orders team owns application services |

These three concepts may overlap in a small system, but as an organization grows they usually separate. One project may hold resources from multiple teams; one owning team may manage resources across multiple regions; one organization-level policy may apply across many resource groups.

## Organizing Resources by Hierarchy and Scope

A common conceptual model can be represented as follows:

```text
Organization
└── Account / Project / Subscription
    ├── Environment (dev, staging, prod)
    │   ├── Deployment region or zone
    │   │   ├── Resource group / Stack
    │   │   │   ├── Network
    │   │   │   ├── Compute
    │   │   │   ├── Storage
    │   │   │   └── Application services
    │   └── Shared environment resources
    └── Account-level policies and settings
```

This is a mental model, not a mandatory structure imposed by a specific provider. Some platforms place environments in separate accounts; others share a single project and separate via groups, networks, or labels. Global resources may also not belong to a specific region. When designing, translate the conceptual model into a practical structure that fits the platform's capabilities.

Higher scopes generally carry wider blast radius. A permission change at the organization level can affect multiple projects; changing a single resource group is usually more contained; changing a single server impacts only a small part of the system. Therefore, permissions to modify broad scopes should be granted sparingly, reviewed carefully, and backed by appropriate approval mechanisms.

## Choosing Criteria to Group Resources

No single criterion fits every system. When deciding which resources belong in the same group, consider the following factors:

### Lifecycle and Rate of Change

Resources that are typically created, updated, and destroyed together can be placed in the same management unit. For instance, an ephemeral test environment for a feature branch might include application servers, a test database, and dedicated access rules. Once testing finishes, the team can tear down the entire environment through a controlled process.

Conversely, a database storing long-lived data should not automatically be bundled into the same short-lived unit as application servers. If an application cleanup action can accidentally delete critical data, the group boundary is too broad or does not accurately reflect lifecycles.

### Purpose and Dependency Relationships

Resource groups should reflect an explainable purpose—for example, a workload, a platform service, or an environment. Components that frequently change together can be managed in the same stack. Components with independent lifecycles or shared across multiple workloads should have their own management unit and communicate through clear interfaces.

### Environment and Criticality

Separating dev, staging, and prod helps contain configuration errors and access rights. Production environments typically require stricter permissions, clearer approval workflows, and tighter backup and monitoring policies. Separate accounts or projects can create strong boundaries; if sharing a scope, corresponding separation conventions and controls are needed.

### Security and Access Scope

Resources with differing security requirements may need separation to apply distinct permissions, network policies, encryption, and auditing. For example, sensitive data may require a dedicated project or account with a narrower set of authorized personnel. Merely attaching a "sensitive" label does not create a security boundary if permissions and policies are not actually enforced based on that label.

### Accountability and Cost

Resource grouping should help identify the responsible team and allocate costs. Labels such as `owner`, `system`, `environment`, or `cost-center` can support reporting and automation. Labels are only valuable when standardized, validated, and paired with remediation processes when missing or incorrect.

## Defining Ownership Boundaries Between Teams

In a multi-team environment, ownership boundaries should be designed around real responsibilities and control. An illustrative organization model:

| Team | Owned infrastructure area | Core responsibilities |
| --- | --- | --- |
| Platform team | Platform accounts, shared networks, internal DNS, identity services | Maintain platform, connectivity standards, permissions, and shared policies |
| Orders application team | Application services, dedicated load balancers, deployment configuration | Application lifecycle, availability, and runtime configuration |
| Data team | Databases, backups, data retention policies | Data protection, recovery, performance, and data access permissions |
| Information security team | Security policies and control requirements within assigned scope | Define standards, review exceptions, and monitor compliance |

Every resource should have one ultimately accountable owner. Other teams may act as consumers, operators, or approvers. For shared resources, document the owning team, how consuming teams request services, and change processes that may affect other consumers.

Ownership boundaries must also be reflected in access permissions. An application team may be allowed to deploy its services but not arbitrarily alter organization-level network policies. Permissions should follow least privilege based on role; emergency or temporary permissions must be time-bound and audited.

## Representing the Model in IaC Code

IaC turns grouping and ownership models into structures that can be reviewed in version control. Code can be organized by ownership unit, workload, and environment, for example:

```text
infrastructure/
├── modules/
│   ├── network/
│   ├── application-service/
│   └── database/
└── live/
    ├── platform/
    │   └── dev/
    ├── orders/
    │   ├── dev/
    │   └── prod/
    └── billing/
        ├── dev/
        └── prod/
```

In this example, `modules/` contains reusable configuration templates; `live/` holds root configurations to deploy specific environments. Directory names are team conventions; they do not automatically create access permissions or state boundaries. Permissions for repositories, pipelines, state backends, and infrastructure accounts must still be configured accordingly.

Ownership and classification information can be expressed using variables or labels. The following HCL example illustrates standardizing shared metadata:

```hcl
variable "environment" {
  type = string
}

locals {
  common_tags = {
    system      = "orders"
    environment = var.environment
    owner       = "team-orders"
    managed_by  = "terraform"
  }
}
```

Resources that support tagging can use `local.common_tags`; the exact attribute name and tagging support depend on the provider and resource type. Teams should establish a mandatory tag list, value formatting rules, and automated checks so metadata does not go missing or become inconsistent.

### Splitting Stacks and State by Boundaries

With stateful IaC tools like Terraform, each root deployment unit typically manages a set of resources and stores that set's status in one state. State boundaries are critical decisions because they affect access permissions, concurrency locking, change plan scope, and the blast radius of apply or rollback operations.

A single state for the entire organization causes small changes to trigger huge plans, widens required permissions, and forces multiple teams to coordinate. Conversely, creating a separate state for every individual resource fragments dependencies and operations. Choose state units based on these factors:

- Whether the resources share the same owner and approval workflow.
- Whether the resources share the same lifecycle and rate of change.
- Whether read or write access to state needs to be restricted by team or environment.
- How many workloads an apply failure could impact.
- Whether dependencies between units can be expressed through stable interfaces.

For example, the platform team can manage the shared network in one state; the orders application team manages application services in separate states for dev and prod; the data team manages databases and backups within separate access boundaries. The exact split depends on scale, tooling, and operational needs.

Never allow two states or two management systems to claim simultaneous ownership over the same resource. If two places declare and apply changes to one resource, states can diverge and one apply can overwrite the other's work. When transferring management ownership, establish a state handoff process and verify ownership before continuing deployments.

### Managing Dependencies Across Boundaries

Separating groups and states does not mean teams operate in complete isolation. Applications may need network details managed by the platform team; services need database endpoints provided by the data team. These dependencies should pass through clear interfaces, such as controlled published outputs, data sources, internal APIs, or service contracts.

Expose only the data consumers actually need. Avoid letting one stack directly read or modify internal structures of another state. Changes to shared interfaces must be communicated and handled compatibly to avoid breaking dependent workloads.

## Design Example: Platform and Orders Application

Suppose an organization runs two environments for the orders application. The platform team manages shared networks; the application team manages web services; the data team manages databases. Boundaries can be designed as follows:

```text
Organization
├── Shared security policies (information security team)
├── Network platform (platform team)
│   ├── dev network
│   └── prod network
├── Orders application (application team)
│   ├── dev stack ───── references dev network
│   └── prod stack ──── references prod network
└── Orders data (data team)
    ├── dev database
    └── prod database
```

When the application team needs to add a web service, it updates the application stack and references the network information published by the platform team. The application team does not need to own or redeclare the entire network. When the data team adjusts backup policies, the change happens within the data boundary under its corresponding approval workflow.

If a change requires simultaneous updates across multiple boundaries, the teams must agree on the sequence and contract between them. For instance, changing a network address range may affect access rules for both the application and database. The change plan must clearly state affected parties, deployment timing, and post-change verification methods.

## Problematic Organization Patterns

| Organization pattern | Problem | How to improve |
| --- | --- | --- |
| Putting every resource into one large group | Hard to restrict access, hard to allocate costs, and expands the blast radius of changes | Split by workload, environment, lifecycle, or actual responsibility |
| Grouping purely by resource type, e.g., all servers in one place | Components of the same application are scattered; changing one workload requires coordinating multiple units | Combine functional, ownership, and lifecycle criteria |
| One separate state per resource | Increases number of dependency interfaces and operational overhead | Choose states by units that can be deployed, approved, and managed independently |
| Multiple teams editing the same resource | Causes conflicts and unclear accountability during incidents | Designate one owner, define consumers, and establish a change process |
| Mixing dev and prod under one broad permission boundary | Experimental actions can impact production | Separate environments and restrict permissions by criticality |
| Using tags without validation | Metadata is missing or wrong; tag-based reports and policies become unreliable | Standardize values and validate in CI/CD or a policy engine |
| Implicitly depending on another team's internal state | Structural changes on the provider side can break consumers | Publish stable outputs or contracts and limit shared data |

## Resource Model Review Process

Before putting an IaC structure into use, a team can review it step by step:

1. **List resources and purpose:** identify workloads, environments, regions, shared resources, and dependencies.
2. **Determine platform scopes:** select accounts, projects, subscriptions, resource groups, or equivalent structures; check inherited policies and permissions.
3. **Assign owners:** explicitly record the responsible team, consumers, approvers, and incident contacts.
4. **Select code and state units:** group resources with matching lifecycles, access needs, and change workflows; avoid multiple states managing one resource.
5. **Define dependency interfaces:** specify what information is published between teams and how interface changes are handled.
6. **Check impact:** verify whether change plans cross intended boundaries or affect other environments.
7. **Review periodically:** check for orphaned resources, missing tags, unnecessary permissions, drift, and changed owners.

A solid resource model must be maintained alongside the organization and system. When a workload changes teams, shared services evolve, or new security requirements emerge, the team must update the IaC structure, access permissions, state, and ownership records together. Periodic reviews help detect ownerless resources or outdated boundaries early.

## Conclusion

Resource groups organize infrastructure; management scope determines where policies and permissions apply; ownership boundaries define who is accountable for lifecycles and changes. When designing IaC, align these three factors with code structure, state, and dependency interfaces. As a result, each team can manage its area with appropriate permissions, changes remain contained within intended boundaries, and infrastructure still connects into a cohesive system.
