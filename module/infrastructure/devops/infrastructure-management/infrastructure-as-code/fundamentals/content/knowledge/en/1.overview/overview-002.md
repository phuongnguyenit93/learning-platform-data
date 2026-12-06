# Problems with Manual Infrastructure Configuration

A software system requires many infrastructure components working together: servers, networks, storage, operating systems, runtimes, accounts and access permissions, load balancers, DNS, certificates, and monitoring tools. For an application to work, each component must be configured properly and remain compatible with the rest.

When configuring manually, engineers typically interact directly through the provider's management console, SSH into servers, or run ad-hoc commands. This approach is easy to start with and works for small experiments. However, as the number of resources, environments, and operators grows, a process built on individual manual actions exposes major risks: inconsistent configurations, changes that are hard to trace, difficulty reproducing environments, and uncertainty over whether the current system still matches its original design.

Infrastructure as Code (IaC) emerged to solve these problems by describing infrastructure configuration in files that can be version-controlled and executed repeatably. To understand the value of IaC, it helps first to recognize the limitations of manual configuration.

## How Manual Configuration Happens

Suppose a team needs to deploy a web application. An operator might create virtual machines in the cloud provider's console, log into each machine to install the web server and runtime, edit configuration files, open network ports, create DNS records, attach TLS certificates, and verify in a browser. These steps might be documented in a runbook, yet the person executing them must still select the right resources, enter commands, verify results, and remember to complete every step.

```text
Deployment request
       |
       v
Create resources in the management console
       |
       v
Log in and configure each server
       |
       v
Configure networking, DNS, permissions, and related services
       |
       v
Verify manually and record results
```

Each step may succeed individually, yet the overall system can still fail if a step is skipped, executed out of order, or applied differently across machines. The process also depends heavily on documentation quality and the operator's experience.

## Common Problems

### 1. Inconsistent Environments

An application typically runs across multiple environments such as development, testing, and production. If each environment is configured through separate manual steps, they can differ in operating system versions, runtimes, software packages, configuration variables, firewall rules, or access permissions.

For example, the testing environment might use a newer runtime version than production. The application runs fine in testing but fails during production deployment. The team then struggles to determine whether the bug comes from the application code or from infrastructure differences.

| Difference Across Environments | Potential Consequence |
| --- | --- |
| Different runtime or library versions | Different application behavior; bugs appear in only one environment |
| Missing or misconfigured variables | Service connections fail or the application starts improperly |
| Different network rules and access permissions | One environment can reach a service while another cannot |
| Different resource sizes or limits | Performance test results do not reflect production |

When configurations are not built from the same standardized description, each environment gradually becomes a unique variant. Reproducing bugs and promoting applications across environments becomes difficult as a result.

### 2. Human Error

Manual operations require operators to track many details: selecting the right account, region, server, resource name, version, and execution order. A small mistake—such as choosing the wrong machine, mistyping a network address, forgetting a permission, or applying the wrong value—can disrupt service or unintentionally widen access.

Risk increases when procedures involve many repetitive steps. An operator might skip a step, copy a value from another environment, or assume a command succeeded without verifying actual state. If part of a procedure completes while another fails, the infrastructure can end up in a partially deployed state.

### 3. Configuration Drift — Divergence Over Time

Configuration drift occurs when the actual configuration of infrastructure diverges from the team's baseline or intended state. Drift often arises when someone makes changes directly on a server or in the management console—for example, updating a package during an incident, opening an extra port for testing, adjusting resource limits, or editing a config file in place.

Those changes may be necessary during an incident. Problems arise when they are not recorded and brought back into the shared management process. Documentation then describes one state while the server runs another. One machine in a group might receive a hotfix while others do not.

Drift makes operational outcomes unpredictable. The next deployment might overwrite manual changes, or a newly restored machine might miss adjustments that existed on the old one. Without periodic checks, teams may discover discrepancies only during deployment, scaling, or incident recovery.

### 4. Difficulty Managing Dependencies and Configuration Order

Infrastructure consists of many interdependent components. An application may need networking and DNS resolution before connecting to a database; a load balancer needs healthy backend targets; an HTTPS service needs a valid certificate and matching port configuration; a deployment account needs the right permissions across related resources.

In a manual workflow, dependency order often lives in the operator's memory or is scattered across multiple documents. Creating a component before its prerequisites are ready can cause operations to fail or leave temporary configurations behind. As the system grows, remembering and coordinating all these relationships becomes increasingly difficult.

### 5. Difficulty Scaling and Reproducing Environments

When adding servers or creating a new environment, the team must repeat many actions. Execution time grows with the number of resources and configuration steps, and variation across runs grows alongside it. A procedure that is manageable for one server becomes time-consuming and error-prone when applied across dozens of machines in multiple regions.

The difficulty becomes even clearer during disaster recovery. If a server is lost and its configuration existed only on that machine or in an operator's memory, the team must investigate and rebuild each component by hand. Small details such as dependency packages, system permissions, service parameters, and network rules can be overlooked, making the new environment differ from the pre-incident one.

### 6. Difficulty Reviewing, Tracing, and Auditing Changes

When changes are made directly in the management console or via SSH sessions, the team may lack a unified history answering who made a change, when it occurred, why it was made, which resources were affected, and what the prior state looked like. Logs from individual tools can assist investigations, but they are often scattered and do not always capture the intent behind a change.

Lacking clear history makes pre-change reviews and post-incident investigations harder. Reviewers also struggle to compare before-and-after states to assess impact. For systems subject to compliance requirements, proving that configurations were reviewed, approved, and applied according to process becomes labor-intensive.

### 7. Security and Secrets Management Risks

Manual operations can expose sensitive information in commands, terminal histories, personal notes, or improperly shared documents. Operators may also grant overly broad permissions to finish work faster and later forget to revoke temporary access. When multiple people manage infrastructure, tracking who holds which credentials and whether that access is still needed grows complicated.

While not an inevitable outcome of every manual action, these are risks that require control. Infrastructure management processes need proper secret storage, role-scoped permissions, auditing of privilege usage, and strict avoidance of placing secrets directly into source code or command history.

## Example: A Small Change Creating a Big Difference

Suppose an operations team runs two web servers serving the same application. While troubleshooting a bug, an engineer logs into the first server, updates a system package, and modifies a service configuration. Afterward, the team forgets to apply the same change to the second server and does not update the operational documentation.

Initially, users may not notice any issue while requests reach the first server. When the first server undergoes maintenance and traffic shifts to the second server, the bug reappears. The team spends time comparing the two machines to find the discrepancy. If the first server suffers a critical failure and must be rebuilt, the fix may also fail to be reproduced.

This example illustrates three interconnected problems: an unrecorded manual change creates drift; drift makes servers inconsistent; and the absence of a reusable description makes recovery difficult.

## When Is Manual Operation Still Appropriate?

Direct manual actions remain useful for short-lived experiments, exploring a new service, investigating incident root causes, or handling emergencies when automated processes cannot respond quickly enough. For a small, temporary change with a clear scope, manual intervention can be a fast way to gather information or restore service.

After resolving the issue, the team should document the change, identify affected resources, evaluate permissions and impact, and either update the canonical configuration description or revert the temporary change. If an operation is repeated frequently or affects multiple environments, that is a clear signal to move it into a controlled, reusable workflow.

## From Manual Problems to Infrastructure as Code Requirements

These limitations point to several requirements for how infrastructure should be managed:

| Problem to Solve | Requirement for the Infrastructure Management Process |
| --- | --- |
| Inconsistent environments | Have a standardized configuration description and a repeatable way to apply it across environments |
| Errors and skipped steps | Automate repetitive steps, validate inputs, and verify outcomes |
| Configuration drift | Track actual state and detect differences from the desired state |
| Complex dependencies | Clearly describe resources and the dependency relationships between them |
| Difficulty scaling and recovering | Be able to rebuild infrastructure from centrally managed descriptions |
| Difficulty reviewing and auditing | Maintain change history, enable plan review, and record approvers |
| Secrets and permission risks | Manage secrets securely, limit permissions, and control how credentials are used |

Infrastructure as Code addresses these requirements by placing infrastructure descriptions into configuration files stored in version control, reviewing changes before applying them, and integrating checks into CI/CD pipelines. For IaC to operate reliably, teams still need to manage state, handle dependencies, test changes, protect secrets, and detect divergence between descriptions and actual infrastructure.

The core idea is transforming configuration knowledge from fragmented individual actions into a process that can be read, reviewed, reused, and controlled. With that foundation, teams are better equipped to build consistent environments, understand the impact of changes, and recover systems predictably.
