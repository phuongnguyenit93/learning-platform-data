# Stateful File-Based Tools vs. Tools That Store State Differently

Infrastructure as Code (IaC) tools all help describe, create, or adjust infrastructure with code, but they do not manage state in the same way. Some tools maintain dedicated state to map resources in code to real-world objects. Some store deployment state inside a managed service. Some rely on the target platform's data store. There are also tools that execute tasks and check state directly on target machines without maintaining a centralized state mapping like Terraform.

Understanding how each tool stores and uses state helps you pick the right tool, design backends, divide ownership, and prevent conflicts when multiple systems manage the same environment.

This article focuses on four groups:

- Tools with dedicated state, typically represented as a state file and stored locally or in a remote backend.
- Tools with state snapshots that delegate storage to the tool's service or backend.
- Tools relying on the infrastructure management service or the platform's data store to hold state.
- Configuration execution tools that do not maintain a centralized Terraform-style resource mapping.

## 1. What Problem Does State Solve?

IaC code describes the desired state. The cloud platform or target system holds the actual state. A tool needs a way to know which existing object corresponds to each declaration in code.

For example, code may declare a server named `application`. When the server is created, the platform returns an identifier such as an instance ID. On the next run, the tool needs to know which instance ID the `application` declaration represents so it can read attributes, detect changes, update, or destroy the right object.

State can contain:

- Resource addresses in configuration and real identifiers on the platform.
- Resource attributes read or received by the provider.
- Information related to dependencies and management ordering.
- Information about version, workspace, stack, or deployment scope.
- Certain sensitive data returned by the provider or tool.

You can visualize the relationship among code, state, and infrastructure as follows:

~~~mermaid
flowchart TD
    CONFIG["IaC code: desired state"] --> ENGINE["IaC tool"]
    STATE["State or deployment management data"] <--> ENGINE
    API["Platform / target machine API"] <--> ENGINE
    ENGINE --> PLAN["Reconcile and plan"]
    PLAN --> APPLY["Execute changes"]
    APPLY --> API
    APPLY --> STATE
~~~

State is not always a file sitting in a project directory. What matters is that the tool has a mechanism to identify the identity and state of the objects it manages. That mechanism can be a local file, object storage, a SaaS service, a platform database, or the target system's API server itself.

## 2. Tools Using Dedicated State Files

### Terraform and OpenTofu

Terraform and OpenTofu maintain state to map resource addresses in configuration to identifiers of real resources. When using the local backend, state is typically stored in a `terraform.tfstate` file in the working directory.

Example configuration:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
  }
}
~~~

After applying, state records that `aws_instance.application` corresponds to the server created on AWS. On the next run, the tool reads state and queries the provider for current status to calculate differences.

Common commands:

~~~bash
terraform init
terraform plan
terraform apply
terraform state list
terraform state show aws_instance.application
~~~

OpenTofu uses a similar state model and workflow. Manage tool, provider, and backend version compatibility when sharing or migrating state across systems.

### Local State vs. Remote State

Using local state fits learning, experimentation, or solo work in small environments. However, when multiple people or pipelines manage an environment together, a file sitting on one person's machine causes problems:

- Other team members do not have the latest state.
- A lost or damaged machine can lose the state file.
- Two people can run apply with different state copies.
- Access control, backups, and change history are hard to enforce.
- CI/CD pipelines cannot easily share state with developer machines.

For shared environments, state is typically stored in a remote backend such as object storage, a dedicated Terraform service, or a platform-supported backend. Backends can provide state locking, versioning, encryption, and access control.

~~~mermaid
flowchart TD
    DEV["Developer workstation"] --> BACKEND["Shared state backend"]
    CI["CI/CD pipeline"] --> BACKEND
    OPS["Operations workstation"] --> BACKEND
    BACKEND --> LOCK["Locking / write control"]
    LOCK --> STATE["One scoped managed state"]
    STATE --> PROVIDER["Provider reads and updates infrastructure"]
~~~

Each environment or management scope should have its own state by design. For example, development, staging, and production can use separate backend keys or workspaces. For critical boundaries, splitting root configurations and separate backends usually provides clearer access control, backups, and blast-radius limits. Do not treat workspaces as an independent security boundary if backend permissions still allow reading or writing all state.

### Advantages and Limitations

| Aspect | Tools with Dedicated State |
|---|---|
| Resource mapping | State links addresses in code to real resource IDs |
| Planning | Can compare code, state, and provider data to generate a plan |
| Moving resources | Provides state move, import, or ownership detachment mechanisms |
| Collaboration | Requires a shared backend and write locking with multiple users or pipelines |
| Security | State can contain sensitive data; requires encryption and access control |
| Recovery | Requires backups, versioning, and state recovery procedures |
| Main risks | Lost, stale, conflicted, or out-of-sync state relative to infrastructure |

One point to remember: state is critical operational data. Never commit real state files into Git alongside source code. If you need to inspect structure, use sanitized sample data with secrets removed. State can hold passwords, tokens, sensitive attributes, or fields marked as `sensitive` in the UI; the `sensitive` marker usually does not mean the data is encrypted inside state.

## 3. Tools Storing State Snapshots in a Backend or Service

### Pulumi

Pulumi lets you describe infrastructure using programming languages such as TypeScript, Python, Go, C#, or Java. Pulumi still needs to store deployment state to know which resources a stack manages and their corresponding attributes.

Pulumi's state is stored as a snapshot in a backend. The backend can be Pulumi Cloud, a self-managed backend, or a local file backend. Therefore, Pulumi is not a stateless tool; the difference is that operators choose where snapshots live and how they are accessed under Pulumi's model.

A Pulumi project is typically organized into stacks, such as development, staging, and production. Each stack has its own configuration and state. When deploying, Pulumi compares the program against the snapshot and state from providers to determine required actions.

You must manage backend access permissions, encryption, snapshot history, locking or conflict prevention, and secrets stored in state. When using Pulumi Cloud, part of backend operations is handled by the service; when using a self-managed backend, the team must design backups, access control, and recovery.

### AWS CloudFormation and AWS CDK

CloudFormation stores stack state and details of stack-managed resources inside the AWS service. Users maintain templates describing desired resources; CloudFormation executes changes and tracks the state of resources in the stack.

Condensed template example:

~~~yaml
Resources:
  ApplicationBucket:
    Type: AWS::S3::Bucket
    Properties:
      VersioningConfiguration:
        Status: Enabled
~~~

When a stack is deployed, CloudFormation stores details about the stack, resources, operation statuses, and service-managed attributes. Users do not need to maintain a corresponding `terraform.tfstate` file in the repository.

AWS CDK is a development layer on top of CloudFormation: CDK code is synthesized into CloudFormation templates, and CloudFormation then deploys and manages the stack. Therefore, when discussing CDK application state, distinguish the CDK code from the CloudFormation service responsible for managing the stack.

CloudFormation supports drift detection for supported resource types and properties. However, do not assume every manual change is automatically fixed immediately. Teams must proactively run drift detection, inspect results, and decide how to bring configurations back to the desired state.

### Azure Bicep and Azure Resource Manager

Bicep is a declarative language for describing Azure resources. Bicep compiles to ARM templates; Azure Resource Manager (ARM) receives the template and executes the deployment within a subscription or resource group scope.

Bicep authors do not need to create a separate Terraform-style state file to map each resource. Azure Resource Manager and Azure resource providers manage the resources, deployment status, and information needed for subsequent operations.

Distinguish deployment history from a full state snapshot in the Terraform sense. ARM has its own resource management model and deployment history. Checking drift, managing permissions, and scoping deployments depend on specific Azure features and how the team organizes resource groups, subscriptions, and deployment stacks.

### Comparing Backend/Service State Tools

| Tool | Description Style | Where Managed State Lives | Typical Management Unit |
|---|---|---|---|
| Pulumi | Program in a programming language | Pulumi Cloud, self-managed backend, or file backend | Stack |
| CloudFormation | YAML/JSON template | CloudFormation service | Stack |
| AWS CDK | TypeScript, Python, Java... code synthesized into templates | CloudFormation manages the stack after deployment | Stack |
| Azure Bicep | Bicep files compiled into ARM templates | ARM and Azure resource providers manage resources/deployments | Resource group, subscription, or deployment scope |

These tools still maintain state data, but users do not operate a standalone state file like Terraform's local backend. Storage and querying responsibilities shift to the service or backend used by the tool.

## 4. Tools Relying on the Target Platform's State

### Kubernetes and the Declarative Model

Kubernetes stores cluster API objects in the control plane's data store, typically etcd. Operators submit manifests describing desired state—for instance, a Deployment requiring three replicas. Kubernetes controllers continuously compare desired state against actual state and take actions to bring the system to the desired state.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/team/web@sha256:...
~~~

When the manifest is applied, the API server stores the Deployment object. The Deployment controller watches the object and creates or adjusts a ReplicaSet; the ReplicaSet controller ensures the right number of Pods. State resides in the cluster's data and controllers, not in a `terraform.tfstate` file that operators must synchronize manually.

Kubernetes is a classic example of continuous convergence. If a Pod is deleted, the controller can create a replacement Pod to meet the desired replica count. However, cluster state only reflects objects submitted to the API server; it does not automatically manage external cloud resources without corresponding controllers or tools.

Helm adds packaging and release management for Kubernetes. Under current default storage configurations, Helm 3 stores release metadata in Kubernetes Secrets; other storage drivers can use ConfigMaps or suitable backends. Thus, Helm also maintains release state inside the cluster without using a Terraform state file.

### Configuration Management Tools Such as Ansible

Ansible typically works on a task model: read inventory, connect to target machines, check current state, and call modules to bring configurations to the desired state. Ansible does not maintain a centralized Terraform-equivalent state mapping for all infrastructure resources.

Example playbook:

~~~yaml
- name: Configure web servers
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is running
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
~~~

When the playbook reruns, the `package` module checks whether the package is installed and the `service` module checks whether the service is running. If the state is already right, the task generally reports no change. Idempotency comes from how modules inspect and adjust state directly on the target machine.

Ansible can store inventories, fact caches, logs, or execution results. That data is useful for operations, yet it is not a resource lifecycle state mapping like Terraform's. Teams must distinguish fact caches from resource state: a fact cache stores host facts gathered for reuse and does not replace an ownership and infrastructure lifecycle management system.

### Differences in Operational Models

| Tool / System | Primary State Location | How Drift Is Detected |
|---|---|---|
| Kubernetes | API server and cluster data store | Controllers continuously compare desired state with cluster state |
| Helm | Release metadata in cluster or backend per storage driver | Comparing release, chart, and Kubernetes resources |
| Ansible | No mandatory central state mapping; reads target machine directly | Modules inspect state when tasks run |
| Terraform managing Kubernetes resources | Terraform state and Kubernetes state | Terraform plan compares state/provider; Kubernetes still runs its own controllers |

A Kubernetes cluster can simultaneously be managed by Terraform, Helm, and controllers. That does not mean all three tools should co-own the same resource. Clearly define who manages the cluster, who manages namespaces, who manages releases, and who manages each object so systems do not overwrite each other's configurations.

## 5. Overall Comparison of State Storage Models

| Model | Example | Where Is State Stored? | Who Operates the State? |
|---|---|---|---|
| Local state file | Terraform/OpenTofu local backend | File in working directory | The person running the tool |
| State file via remote backend | Terraform/OpenTofu with remote backend | Object storage or backend service | Backend ops team and access administrators |
| Snapshot via backend | Pulumi | Pulumi Cloud, self-managed backend, or file backend | Service provider or self-managing team |
| State stored by IaC service | CloudFormation | CloudFormation service | AWS manages service infrastructure; users manage permissions and stacks |
| State inside control plane | Kubernetes | Cluster API server and etcd | Cluster operations team |
| Direct check on target machines | Ansible | State on hosts; optional fact cache and logs | Team managing inventory, target hosts, and execution workflows |

Do not classify tools simply into "stateful" and "stateless". A more accurate question is: what state is maintained, who owns it, where is it stored, when is it updated, and which actions depend on it?

## 6. Choosing a Model Based on Needs

Tool selection should start with resource types and how the team operates them.

| Need | Suitable Model | Rationale |
|---|---|---|
| Managing resource lifecycles across multiple clouds | Terraform/OpenTofu with remote backend | Provides state mapping, planning, and a broad provider ecosystem |
| Writing infrastructure in a programming language | Pulumi | Uses familiar abstractions and languages, managed by stack |
| Infrastructure primarily on AWS | CloudFormation or CDK | AWS service manages stacks and resource state |
| Azure infrastructure in declarative style | Bicep and ARM | Integrates with Azure's resource provider and deployment scope model |
| Maintaining application state in a cluster | Kubernetes manifests and controllers | Control plane stores objects and converges continuously |
| Configuring OS, packages, and services on machines | Ansible | Modules inspect host state directly, suited to configuration tasks |
| Coordinating cloud provisioning and server config | Infrastructure IaC combined with Ansible | Each tool handles an appropriate boundary |

For example, Terraform can create networks, servers, and load balancers. Once servers are ready, Ansible installs packages and configures services. Kubernetes can then manage applications running inside the cluster. In that setup, responsibility boundaries should be defined as:

- Terraform manages the lifecycle of cloud resources declared in Terraform state.
- Ansible manages OS configuration and services on hosts through modules.
- Kubernetes manages workload objects inside the cluster.
- Helm manages releases of applications installed in the cluster.

This coordination remains stable only if tools do not write to the same attribute or resource without explicit handoff conventions.

## 7. Rules for Protecting State and State Data

Whether state resides in a file, a SaaS service, or a platform data store, it must be protected. Anyone who can alter state or management data can influence decisions to create, update, or destroy resources.

Principles to apply:

**Restrict access.** Grant read or write access to state only to necessary people and pipelines. Separate permissions by environment and management scope. Do not share one broad admin identity across all jobs.

**Encrypt in transit and at rest.** Use TLS for backend connections and encrypt stored data. Review key management policies, key rotation, and decryption permissions.

**Use locking or concurrent write protection.** Backends must prevent concurrent apply runs from writing to the same state simultaneously. If a service lacks locking, coordinate locking at the pipeline level.

**Enable backups and versioning.** Be able to restore prior state versions after errors. Test recovery periodically, because an untested backup does not prove the recovery process works.

**Control logs and artifacts.** Plan files, state exports, reports, and logs can contain sensitive data. Do not upload them to public locations or attach them to tickets without proper access controls.

**Never edit state manually without a procedure.** Use tool-supported state management commands or features to import, move, or remove bindings. Back up first, understand the impact, and verify afterward.

## 8. Migrating or Changing State Storage

When changing backends, switching tools, or transferring management ownership, handle state data carefully. A mistake can make a tool think a resource does not exist and propose recreating or accidentally deleting objects.

A migration workflow should include:

1. Accurately identify current resources and state scope.
2. Pause pipelines or other operations that could write to state during migration.
3. Create a state backup and store it with controlled access.
4. Prepare the new backend or management system, verifying access permissions and locking.
5. Use tool-supported migrate/import mechanisms to transfer state or adopt resource management.
6. Verify mappings between code addresses and actual IDs.
7. Generate a plan or equivalent comparison step to confirm there are no unexpected creates, replacements, or deletions.
8. Re-enable pipelines only after verifying and recording the new owner.

Do not let two tools adopt management of the same resource just because migration is incomplete. When transferring ownership, execute a clean handoff: the old tool stops managing the resource before the new tool starts, using each tool's proper import or state migration mechanism.

## 9. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Committing real state to Git | Exposes sensitive data and creates competing state copies | Store state in a controlled backend |
| Each person using local state for the same production | State copies diverge; plans do not reflect the same reality | Use a shared backend and locking |
| Assuming Pulumi is stateless because there is no tfstate file | Neglects protecting snapshots and backends | Manage the Pulumi backend and access permissions |
| Mistaking CloudFormation deployment history for a full state file | Misunderstands how the service manages stacks and drift | Inspect stack/resource statuses and corresponding drift features |
| Mistaking Ansible fact cache for state mapping | Treats cache as resource ownership source | Understand cache holds host facts; tasks/modules still inspect target state |
| Terraform and Helm both managing the same Kubernetes object | Two tools can overwrite or delete each other's config | Separate resource and release boundaries |
| Not backing up before migrating state | Hard to recover if mappings break | Back up and verify plans before and after migration |
| Granting overly broad state read permissions | Unauthorized users can view sensitive data | Apply least privilege and separate environments |
| Sharing one state across unrelated scopes | Increases blast radius and complicates access control | Split state along lifecycle and responsibility boundaries |

## Checklist for Choosing Tools and Designing State

- [ ] Identify whether the tool has dedicated state mapping, backend state snapshots, or relies on platform state.
- [ ] Know exactly whether state lives in a file, object storage, managed service, or control plane.
- [ ] Assign responsibility for backups, locking, versioning, and recovery.
- [ ] Split state, stacks, workspaces, or resource groups along sensible management boundaries.
- [ ] Never commit real state, sensitive plans, or secret data to repositories.
- [ ] Grant state read/write permissions by user, pipeline, and environment.
- [ ] Ensure each resource has one clear lifecycle owner.
- [ ] Distinguish state mapping, deployment history, fact caches, and actual state on target machines.
- [ ] Have a process for detecting drift and handling out-of-band changes.
- [ ] Have a migration/import procedure and plan verification after transferring ownership.
- [ ] Verify pipelines target the right backend, stack, workspace, subscription, or cluster.
- [ ] Document tool, version, backend, and management scope in operational docs.

How state is stored is a core part of designing an IaC ecosystem. State files give tools explicit resource mappings; managed backends or services offload direct storage overhead; control planes support continuous convergence; and configuration tools like Ansible inspect state directly on target machines. When teams understand who holds state, who can modify it, and which part of infrastructure each tool owns, they can coordinate tools safely and keep environments consistent.
