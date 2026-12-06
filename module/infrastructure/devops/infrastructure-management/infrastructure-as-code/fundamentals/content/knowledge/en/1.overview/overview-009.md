# Concepts to Distinguish Before Learning a Specific Tool

Infrastructure as Code (IaC) helps describe, provision, and modify infrastructure using files that can be read, reviewed, and managed like source code. When starting with IaC, it is easy to confuse desired configuration, existing infrastructure, state data stored by the tool, or creating servers versus configuring software inside those servers. Without distinguishing these concepts, learners can misread change plans, accidentally overwrite running resources, or build environments that are difficult to reproduce.

This lesson establishes a tool-agnostic mental model, independent of any specific tool's syntax or naming. Once these concepts are clear, you can apply them when learning any IaC platform.

## 1. What Is Infrastructure as Code?

A system's infrastructure can include virtual networks, subnets, servers, load balancers, databases, storage, DNS, firewalls, access permissions, and managed services. Historically, engineers created and configured these components through management consoles or manual steps. IaC puts infrastructure descriptions into structured files and uses automated tools to turn those descriptions into real resources.

A typical IaC workflow includes:

- **Configuration code:** describes required resources, their attributes, and relationships between them.
- **IaC tool:** reads configuration, compares it against known infrastructure information, and calculates changes to perform.
- **Provider or integration plugin:** communicates with the target platform's API, such as a cloud provider, virtualization platform, or configuration management system.
- **Actual infrastructure:** resources currently existing and serving the system.
- **State:** data the tool uses to record links between declared objects and real resources, along with details needed for subsequent runs.

High-level diagram:

~~~mermaid
flowchart TD
    A["IaC code in version control"] --> B["IaC tool"]
    B --> C["Compute change plan"]
    C --> D["Provider or integration API"]
    D --> E["Actual infrastructure"]
    B <--> F["State"]
    E -. "Observable information" .-> B
    C --> G["Review and approve"]
    G --> D
~~~

IaC is not simply committing a server-creation script to Git. Its value lies in describing infrastructure structurally so history can be reviewed, configs reused, changes validated, and execution kept consistent. An ad-hoc script can still be useful, yet if you cannot clearly determine which resources are managed, what the desired state is, and what the next run will do, that script does not deliver the full properties expected of an IaC workflow.

IaC also does not automatically guarantee secure or high-quality infrastructure. Configuration code can still open network ports too broadly, grant excessive permissions, create costly resources, or expose secrets. Results depend on how code is organized, how plans are checked, how state is managed, access controls, and deployment workflows.

## 2. Desired State, Actual State, and State

These three concepts are related but not synonymous.

### Desired State

Desired state is what operators want the system to have. It is expressed through configuration code and input values. For example, a service needs two servers of the same type, placed in a private subnet, fronted by a load balancer, allowing application traffic only from the load balancer.

This description expresses intent. It does not prove that the resources were successfully created or still exist.

### Actual State

Actual state is what currently exists on the target platform at a given moment. A server might have been deleted in the management console, a firewall rule edited manually, or a resource created outside the IaC workflow.

Actual state can change without any new commit in the code repository. Therefore, reading configuration code alone is not enough to conclude infrastructure is running as described.

### IaC Tool State

State is data maintained by the tool to track the resources it manages. State typically maps logical names or addresses in code to resource identifiers on the target platform. It may store additional attributes, dependency metadata, and information needed to compute changes.

State is neither a complete, instantaneous mirror of all infrastructure nor configuration code. Think of it as:

| Concept | Answers the Question | Example |
|---|---|---|
| Desired state | What do we want? | Two servers, a private network, one load balancer |
| Actual state | What currently exists on the platform? | One server was deleted, a network rule changed |
| State | What is the tool recording and mapping? | The server's logical address mapped to a cloud resource ID |

The three states can fall out of sync. For instance, code requests two servers and state records two servers, yet one server was deleted directly in the cloud console. Desired state and state may still show two servers while actual state has only one. The tool must re-observe the platform to detect the discrepancy and plan recovery.

Another scenario is when resources still exist while state is lost. The tool may no longer know which configuration owns those resources. Running creation blindly could create duplicate resources. Such situations usually require restoring state from backup or bringing existing resources under management via the tool's import/adopt mechanism.

**Key takeaway:** configuration code describes intent; the platform holds actual infrastructure; state helps the tool track managed resources. Never arbitrarily edit or delete state to resolve a discrepancy without understanding the relationship among these three parts.

## 3. What Is Drift?

Configuration drift occurs when actual infrastructure differs from the state described or expected in IaC code. Drift can arise because:

- An operator edits resources directly via UI or CLI.
- Another team or tool modifies resources without updating IaC code.
- A resource is deleted, replaced, or altered unexpectedly.
- An automatic platform update changes actual attributes away from configuration.
- Configuration code is updated but not yet applied.

For example, code specifies that application servers accept connections only from the load balancer. An operator temporarily opens an admin port to the Internet while troubleshooting an incident and forgets to close it. Infrastructure may still work, yet it has drifted from desired configuration and created a security risk.

Drift does not automatically mean the system is broken. It means a discrepancy exists that must be understood and addressed. Handling depends on whether the out-of-band change was intentional:

1. If the manual change is unwanted, update infrastructure to restore the approved state.
2. If the change is a new requirement, update IaC code, review the plan, and apply so code and infrastructure reflect the decision.
3. If intent is unclear, pause automated applies and verify with the system owner.

Do not assume all drift must be overwritten. An out-of-band change could be an emergency fix or valid operational adjustment. Before synchronizing, establish which state is acceptable.

## 4. Declarative and Imperative Approaches

These two approaches describe how you instruct a system to perform work.

**Declarative** focuses on the end result. The author describes desired resources and attributes; the tool decides what to create, update, or replace to reach that outcome.

Illustrative example, independent of any specific tool's syntax:

~~~yaml
application_environment:
  network: private
  application_servers:
    count: 2
    size: small
  database:
    backups_enabled: true
  inbound_access:
    source: load_balancer
    application_port: 8443
~~~

The description above states that the environment needs two small application servers, a private network, and a database with backups enabled. It does not prescribe which API commands to run or in what order.

**Imperative** focuses on steps to execute. The author specifies exact actions and order—such as creating a network, creating a subnet, creating servers, installing packages, and starting services.

~~~text
1. Create private network.
2. Create application subnet.
3. Create two servers in the subnet.
4. Install dependency packages on each server.
5. Start application service.
~~~

Imperative approaches fit when detailed sequencing is required or when executing a specific procedural task. Declarative approaches excel when describing target state and letting a tool compute differences. Many systems combine both: most resources are declared declaratively while certain bootstrap or integration steps run as imperative tasks.

Do not conclude that declarative is always superior or imperative is always obsolete. Choose based on the nature of the work, state-control needs, and operational requirements. For long-lived infrastructure, describing desired state and managing diffs generally makes reviews, repeatability, and recovery easier to control.

## 5. Provisioning, Configuration Management, and Application Deployment

These activities often appear in the same workflow yet address distinct layers.

| Activity | Primary Goal | Examples |
|---|---|---|
| Provisioning | Create or modify foundational resources | Create networks, VMs, disks, databases, access permissions |
| Configuration management | Bring an OS or server to required configuration | Create users, install packages, manage config files, enable services |
| Application deployment | Deliver an application version into a runtime environment | Release images, update binaries, switch application versions |

For instance, bringing a web application onto a new environment may require provisioning networks and servers, configuring the OS and installing runtimes, and then deploying the application version. One tool or platform might support multiple activities, yet conceptual boundaries remain helpful because each layer has its own lifecycle, permissions, and verification methods.

IaC is widely used for provisioning. It can also manage parts of system or service configuration. However, clarify which tool owns each configuration attribute. If two systems manage the same attribute, they may continually overwrite each other. For example, if IaC sets server size to one value while an autoscaler adjusts it independently, without clear ownership rules the two systems will repeatedly fight each other.

## 6. Resource, Dependency, and Module

A **resource** is a declared and managed infrastructure object, such as a network, virtual machine, storage bucket, or DNS record. Resources have their own attributes, identifiers, and lifecycles. Creating, updating, replacing, or deleting a resource impacts the system differently.

A **dependency** indicates that one resource requires another resource to exist or be ready before an operation runs. For instance, a server needs a subnet; a load balancer needs a target server group; a DNS record needs a service address or hostname. Tools can infer some relationships from references in configuration, or authors must declare them explicitly.

Dependencies usually form a directed graph. The tool uses that graph to determine execution order. If two resources have a circular dependency on each other, planning may fail to find a valid order. Understanding dependencies helps learners read plans and diagnose why a change cannot run.

A **module** is a unit packaging resources and related logic into a reusable component. For example, a network module can create a network, subnets, and routing rules; an application module can create a server group and load balancer. Modules should expose clear inputs and useful outputs to callers.

Do not confuse a module with an environment. A module describes a reusable component; an environment is a deployment instance or configuration set for a purpose such as development, staging, or production. The same module can be used across multiple environments with different input values.

## 7. Idempotence, Repeatability, and Reproducibility

These three concepts are related yet describe different properties.

**Idempotence** means executing the same operation multiple times under the same conditions produces the same system state as executing it once. For example, an operation ensuring a system user exists will not create duplicate users on every run. Once the user exists and is configured properly, subsequent runs make no further changes.

Idempotence does not mean every run does nothing. If actual state differs from desired state, the first run may create or fix resources; subsequent runs, once state has converged, make no changes. A script that blindly runs a create command without checking state typically lacks this property.

**Repeatability** is the ability to rerun a workflow with the same controlled inputs and conditions to obtain consistent results. This requires versioning code, inputs, tools, and dependencies.

**Reproducibility** emphasizes the ability to rebuild an equivalent environment from recorded information and components. If a configuration references an unpinned image version, unpinned dependency packages, or a secret unreachable via the workflow, rebuilding may produce a different outcome than before.

A good IaC workflow aims for all three properties, yet you cannot assume them merely because infrastructure is described as code. Authors must control inputs, versions, dependencies, and side-effecting operations.

## 8. Plan, Apply, and Destroy

Many IaC tools separate calculating changes from executing them.

- **Plan:** shows which resources the tool expects to create, update, replace, or delete to move closer to desired state.
- **Apply:** executes the identified and approved changes.
- **Destroy:** removes resources within the managed scope as requested.

Plans are crucial inputs for review. Readers must check which resources are replaced or deleted, which attributes change, the blast radius, and whether sensitive resources or critical data are involved. A plan can be syntactically valid yet inappropriate for operational goals.

A plan also reflects information at the time it was calculated. If infrastructure changes afterward, apply results may differ from expectations or require recalculation. Therefore, for critical changes, minimize the window between review and apply, and verify the plan remains valid.

For instance, resizing a server may require only an in-place update on one platform yet require replacing the resource on another. Reviewers must inspect the exact action in the plan rather than looking only at a single changed line in configuration.

## 9. Mutable and Immutable Infrastructure

**Mutable infrastructure** allows updating running resources in place, such as editing server configurations or upgrading software directly on the machine. This can suit long-lived systems or hard-to-replace resources, yet over time servers can diverge due to their individual change histories.

**Immutable infrastructure** favors creating new resources or images when changes are needed, testing them, and shifting traffic or roles to the new version. Old resources are retired after safe cutover. This approach reduces accumulation of manual drift on machines, though it requires proper deployment, cutover, and data-persistence workflows.

The two approaches are not strictly mutually exclusive. A system might use immutable application servers while updating settings on certain managed services in place. For persistent data, design storage and backups separately; never delete a data-bearing resource merely to replace the compute tier.

## 10. IaC Code, State, and Secrets

IaC code is typically stored in version control so teams can inspect history, review changes, and revert configuration versions. State serves the tool's resource tracking and may contain identifiers, attributes, or sensitive data. These data types serve different purposes.

| Data | Role | Typical Management |
|---|---|---|
| IaC code | Describes desired configuration | Version control, review, automated checks |
| Configuration values | Supplies parameters per environment | Managed per environment, restricted edit permissions |
| State | Tracks mappings and metadata for managed resources | Stored with access control, concurrency locking, and backups |
| Secrets | Supplies credentials or confidential data | Secret manager or secure secret injection mechanism |

Never place passwords, tokens, private keys, or credentials in source code. Marking a variable as sensitive in tool output does not mean its value is omitted from state. Understand where the tool stores data, who can read it, and how it is encrypted and backed up.

In team workflows, shared state needs mechanisms to prevent concurrent writes. If two people apply changes to the same state without locking or coordination, tracking data can conflict. Backing up state is also vital because losing state can sever the tool's link between code and existing resources.

## 11. Environments, Input Variables, and Consistency

Development, staging, and production typically share infrastructure structure while differing in parameters. For example, development may use fewer servers and smaller resources; production requires higher capacity, backups, and stricter access controls.

One module can be reused across multiple environments by passing different input values. However, control intentional differences. If each environment has its own copied and separately edited code, they can gradually diverge and become hard to upgrade uniformly.

Consistency does not mean every environment must be identical. It means core structures and rules are shared, while differences are declared explicitly, justified, and reviewable. Values such as machine sizes, replica counts, deployment regions, and backup policies should be managed intentionally rather than scattered across files.

## 12. Comprehensive Example: Building an Environment for a Web Application

Suppose a team needs to create an environment for a web application consisting of a private network, two application servers, a load balancer, and a database.

1. The team describes the **desired state**: required resources, attributes, and access policies.
2. Resources are linked via **dependencies**: the subnet must be ready before servers; the server group must be defined before attaching to the load balancer.
3. Configuration is split into **modules** such as networking, application, and data for reuse.
4. The tool reads code and **state**, observes infrastructure, and generates a **plan** for differences needing handling.
5. Operators review the plan, especially resource replacements or deletions and permission changes.
6. After approval, the team **applies** the plan and verifies results on the platform.
7. State is updated to link resources in code with actual resources.
8. If someone manually modifies a network rule, **drift** may occur. The team determines whether the change is valid, updates code if needed, and returns infrastructure to an agreed state.
9. When spinning up a new environment, the team reuses version-controlled modules and inputs to improve **repeatability** and **reproducibility**.

This example shows IaC is an infrastructure management lifecycle. Writing configuration is only part of it; operators must also understand state, review changes, handle drift, and protect management data.

## 13. Self-Check Questions Before Learning a Tool

When reading an IaC example or change plan, try answering these questions:

- Does this file describe desired state or contain a sequence of commands that must run in order?
- Which resources are managed? Which are owned by another system or team?
- What is state tracking, where is it stored, and who has access?
- If a resource is edited directly outside code, how will the tool detect and handle it?
- Does the plan create new resources, update in place, replace, or delete any resources?
- What are the dependencies between resources? Is there any risk of circular dependency?
- Which configurations are reused across environments and which differences are intentional?
- Which values are secrets? Could they appear in code, logs, outputs, or state?
- Is re-running the workflow safe? Are inputs and dependency versions pinned enough for reproduction?

If you can clearly explain these questions, you have the foundation to approach a specific IaC tool's syntax and workflow. As you transition to a tool, keep mapping tool-specific terms back to the general concepts: desired configuration, resource, dependency, state, plan, apply, and drift. That helps you understand the substance of infrastructure changes rather than merely memorizing commands.
