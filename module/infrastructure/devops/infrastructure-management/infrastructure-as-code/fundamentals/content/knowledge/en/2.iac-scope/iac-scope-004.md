# Cloud, On-Premises, and Hybrid Environments

Infrastructure as Code (IaC) can manage infrastructure in many places: on cloud platforms, in organization-operated data centers, and in hybrid environments combining both. The scope of adoption depends on how resources are supplied, the management interfaces supported by the platform, the team's level of control, and the responsibility boundaries between parties.

What these environments have in common is that teams describe desired resources and configurations in code, manage changes under control, and reconcile results against the real system. The differences lie in how infrastructure is reached, automation capabilities, resource provisioning times, ownership, and operational constraints. Understanding these differences helps in selecting tools, designing state, and building appropriate pipelines.

## Three infrastructure deployment models

### Cloud infrastructure

Cloud infrastructure consists of compute, storage, networking, and platform services delivered through a cloud provider. Organizations typically create and modify resources via APIs, management consoles, or command-line tools. The provider is responsible for operating part or all of the physical layer; the customer manages the layers assigned under the chosen service model.

Common service models have different scopes of responsibility:

- **IaaS (Infrastructure as a Service):** the customer manages many components such as virtual machines, virtual networks, disks, and guest operating systems; the provider manages the data center and underlying hardware.
- **PaaS (Platform as a Service):** the provider additionally manages the operating system, runtime, or execution platform; the team focuses on configuring services, data, and applications within the capabilities provided by the platform.
- **Managed services:** the provider operates a specific component such as a database, message queue, or analytics service. The team can still manage configuration, permissions, networking, backup policies, and parameters supported by the API.

IaC typically interacts with the cloud through providers or APIs. A single definition can create virtual networks, subnets, virtual machines, load balancers, storage buckets, databases, or access policies. Manageability depends on whether the provider offers corresponding APIs and providers, as well as the permissions granted to the deployment identity.

Cloud is suitable when fast provisioning, elastic scaling, multi-region deployment, or managed services are needed. However, teams must control resource costs, API rate limits, quotas, data residency regions, security policies, and dependencies on provider services. Creating resources with code does not automatically guarantee that those resources are cost-effective or policy-compliant.

### On-premises infrastructure

On-premises infrastructure is infrastructure owned or directly operated by an organization within its own data center, server room, or private facility. Resources can include physical servers, virtualization systems, switching and routing networks, firewalls, storage appliances, power, and cooling systems.

IaC can manage many layers of an on-premises environment, though connectivity methods are usually more diverse than in the cloud:

- Virtualization platforms or private clouds may expose APIs to create virtual machines, virtual networks, and volumes.
- Network devices may support APIs, management protocols, or command-line interfaces to configure VLANs, routing, firewalls, and related policies.
- Physical servers may support hardware management interfaces such as Redfish or vendor tools for inventory, configuration, and power control.
- The operating system and software inside servers can be configured using configuration management tools or automation workflows over controlled connections.
- Some operations such as rack installation, cabling, disk replacement, or power expansion still require physical procedures and data center staff.

Consequently, on-premises IaC often combines multiple tools. A VM provisioning tool may create machines and networks; a configuration management tool installs the operating system, agents, and services; vendor-specific tools may manage network or storage appliances. Not every device has a complete API, and not every physical operation can be turned into code.

> **Example:** A team can use Terraform or OpenTofu to create virtual machines on a virtualization platform, and then use Ansible to configure hostnames, service accounts, software packages, and application configuration. Both tools manage different layers, but must have a clear input and output contract.

On-premises fits when an organization requires direct control over hardware, has data locality requirements, low internal latency needs, specialized equipment, or existing infrastructure investments. The team must take responsibility for spare capacity, hardware lifecycle, maintenance, data center capacity, and site resilience. Server provisioning is also constrained by available physical equipment and resources.

### Hybrid environments

A hybrid environment connects on-premises infrastructure with one or more cloud platforms. A system might keep legacy business systems or databases in a data center while running a new application tier in the cloud. Another organization might use the cloud for seasonal scaling, off-site backups, or deploying services that need to reach users across multiple regions.

Hybrid is not merely having servers in two places. Components that typically need coordination include:

- Network connectivity between the data center and the cloud, such as VPNs or provider-supported dedicated connections.
- Routing, DNS resolution, IP address management, and firewall rules across network zones.
- Identities, authentication, authorization, and digital certificates for users, servers, and services.
- Data flows, backups, synchronization, encryption, and data residency requirements.
- Monitoring, logging, incident management, and change workflows applicable to both environments.

IaC helps describe these components as code and coordinate their lifecycles. However, each environment may use different APIs, tools, operational teams, and change schedules. Therefore, hybrid architectures must clearly define which stack manages which resources, what data is shared, and the dependency order between stacks.

## Comparing IaC scope by environment

| Aspect | Cloud | On-premises | Hybrid |
|---|---|---|---|
| Resource location | Provider's data centers | Organization's data center or facility | Combines multiple sites and platforms |
| Management interface | Usually relatively uniform APIs and providers within each platform | May include APIs, CLIs, management protocols, and vendor-specific tools | Multiple interfaces and management domains coexist |
| Provisioning | Usually fast, on-demand and quota-based | Depends on available capacity, hardware, and physical processes | Depends on both cloud speed and on-premises capacity |
| Tools | Terraform/OpenTofu, Pulumi, CloudFormation, Bicep, and native tools | Terraform/OpenTofu, Ansible, virtualization, networking, storage, and configuration management tools | Combines cloud providers, on-premises tools, and configuration automation |
| Main constraints | Cost, quotas, regions, IAM, APIs, and provider-specific services | Hardware, capacity, device compatibility, maintenance, and network access | Connectivity, DNS, IPAM, identity, data, and cross-environment ownership |
| Drift risk | Changes on console, API, or automated services | Direct changes on devices, hypervisors, or operating systems | Drift can occur on both sides and at the connectivity layer |

No single model is always better than the others. The choice depends on application requirements, data regulations, latency, cost, team capabilities, required level of control, and existing systems.

## Which layers does IaC manage?

To define scope, infrastructure should be divided into layers with clear responsibilities. A common division is:

| Layer | Example resources | How IaC typically participates |
|---|---|---|
| Physical layer | Servers, racks, power, cabling, storage appliances | Inventory and configuration management for API-capable devices; physical installation still follows physical procedures |
| Compute platform | Hypervisors, virtualization clusters, VMs, autoscaling groups | Creating and configuring resources via API or platform tools |
| Networking and connectivity | VPC/VNet, VLANs, subnets, routers, firewalls, VPNs, DNS | Declaring addressing, routes, policies, and connectivity relationships |
| Storage and data | Disks, volumes, object storage, databases, backup policies | Creating resources, configuring encryption, permissions, backups, and service parameters |
| Operating system and runtime | Users, packages, services, agents, runtimes | Using configuration management tools or image builds to establish a standard state |
| Application platform | Kubernetes clusters, namespaces, ingress, platform services | Managing clusters and platform configuration with tools suited to each layer |
| Identity and security | Roles, policies, service accounts, certificates, secret references | Granting permissions, setting policies, and linking to secrets management systems |

Boundaries between layers can shift by architecture. For example, a managed cloud database service abstracts away the operating system and hardware, whereas a database running on an on-premises server requires the organization to manage those layers as well. When designing IaC, document what the team controls, what the provider controls, and what another team manages.

Two tools should not manage the same attribute of the same resource without a clearly designed coordination mechanism. For example, if IaC configures a firewall rule while another system repeatedly overwrites that rule, the two systems will produce recurring drift. Designate a single source of truth for each resource or attribute group.

## Designing IaC architecture for hybrid environments

A hybrid system typically has multiple independent IaC stacks. For example, a cloud network stack manages the VPC and VPN; an on-premises stack manages VLANs and gateways; an identity stack manages roles; an application stack manages VMs or services. Stacks exchange necessary values such as network CIDRs, endpoint addresses, resource IDs, or DNS names.

The diagram below illustrates this conceptual organization:

```mermaid
flowchart TB
    G[Git: IaC code and shared modules] --> P[CI/CD: validate, plan, and approve]
    P --> R1[Runner in cloud region]
    P --> R2[Runner in on-premises management network]
    R1 --> C[Cloud APIs]
    R2 --> O[Virtualization, network, and storage APIs]
    C <-->|VPN or dedicated link| O
    C --> V[Cloud resources]
    O --> H[On-premises resources]
    V --> M[Monitoring and drift detection]
    H --> M
    M --> G
```

When implementing such an architecture, keep in mind:

1. **Split stacks by ownership and lifecycle.** Core networking, VM platforms, data services, and applications may have different owners, change schedules, and risk levels. Separating stacks limits the blast radius of a single plan or apply.
2. **Declare contracts between stacks.** Outputs from a network stack might be IP ranges or connection IDs; application stacks consume those values through controlled sharing mechanisms. Share only necessary data and avoid exposing secrets through ordinary outputs.
3. **Clarify dependency ordering.** Networking, DNS, and identity may need to be ready before deploying applications. Pipelines must orchestrate the sequence and include checks confirming that dependent services are actually operational.
4. **Keep state scoped to management boundaries.** Each stack or environment should have its own state aligned with access permissions and lifecycle. Avoid using one single state for the entire cloud, data center, and all application teams if doing so makes the blast radius too large.
5. **Place runners where they can reach targets.** Cloud runners need to authenticate to cloud APIs; on-premises runners need network paths and administrative permissions to internal systems. Dedicated runners per zone can avoid exposing management networks externally.
6. **Manage cross-environment changes.** A change to IP addresses, network routes, or certificates can impact both sides. Plans should be reviewed alongside related stacks and deployed in a defined sequence.

For example, a web application running in the cloud needs to access an on-premises database. IaC can manage the cloud network, application subnets, VPN or dedicated connection, routes, firewall rules, and DNS configuration. The database itself may still be operated by another team. The application team should receive the endpoint and connection details through an approved mechanism; passwords or access keys must come from a secret manager, not be written into outputs or source code.

## Choosing tools by environment

An IaC tool may support multiple platforms, but support quality varies. Evaluate providers, documentation, API update speed, state reading capabilities, drift detection, and community quality before adopting it in critical systems.

| Tool group | Common role | Selection considerations |
|---|---|---|
| Terraform and OpenTofu | Declaring resources via providers across cloud, virtualization, and some network systems | Check provider completeness, state backends, locking, and handling of out-of-band changes |
| Pulumi | Describing resources using programming languages and provider libraries | Evaluate language skills, package management, state, and execution plan reviewability |
| CloudFormation, Bicep, and native tools | Managing resources within a specific cloud ecosystem | May offer deep native service integration, but less convenient when managing heterogeneous platforms |
| Ansible, Chef, and Puppet | Configuring OS, software, appliances, or maintaining configuration state | Must clearly define scope relative to provisioning tools to avoid two tools managing one attribute |
| Packer and image builders | Creating standardized VM or server images | Reduces initialization steps; images still require updates, scanning, and version management |

Multiple tools can be used in the same system. What is essential is defining which tool is responsible for each layer, how data is passed between them, where state is stored, and how failures in a step are handled. A long list of tools does not automatically yield a good architecture if ownership and change flows are unclear.

## Managing state and cross-environment dependencies

State is the data an IaC tool uses to map code declarations to actual managed resources. In multi-environment systems, state must be separated along meaningful boundaries—such as by environment, cloud account, virtualization cluster, or resource group with a shared owner.

Several key principles:

- Use an appropriate backend per tool, with access controls, encryption, backups, and update locking where supported by the platform.
- Grant read and write permissions on state according to least privilege. Reviewers of changes may not need permission to modify state.
- Do not share state by sending files via email or storing them in public code repositories.
- Use outputs, data sources, or controlled integration interfaces to exchange information between stacks. Avoid depending on directly reading the internal structure of another state.
- Document cross-cloud and on-premises dependencies, including owners, inputs, outputs, and deployment order.
- Prepare state backup and recovery procedures. Losing state does not mean physical resources have disappeared, but the tool may lose the mapping needed to manage them safely.

In hybrid environments, a single deployment may involve multiple backends or authentication systems. Do not assume that one IaC transaction can atomically update all resources across multiple platforms. If one step succeeds and a subsequent step fails, the team must know the partial state, how to resume or recover, and how to avoid creating duplicate resources.

## Detecting and handling configuration drift

Configuration drift occurs when the actual state differs from the state described or managed in code. Drift can stem from manual operations in a cloud console, direct changes in a hypervisor, configuration commands on a switch, another operational tool, provider updates, or out-of-band changes.

Drift detection capability depends on APIs and providers. A tool can only compare attributes that it can read and understand. Devices without complete APIs, hidden attributes, or hardware states not represented in the provider may not show up in a plan. Therefore, a report showing no drift does not prove that the entire environment is free of divergence.

A handling workflow should include:

1. Detecting differences via scheduled plans, configuration checks, or dedicated monitoring systems.
2. Identifying affected resources, attributes, environments, and services.
3. Tracing the source of the change and confirming whether it was approved.
4. Deciding whether to update code to reflect the approved new state, or restore infrastructure to the standard state.
5. Applying the change through the authorized tool and workflow; re-verify both sides if the change involves hybrid connectivity.
6. Updating documentation, policies, or operational procedures if the cause of drift could recur.

Do not automatically overwrite every drift as soon as it is detected. An out-of-band change might be an approved incident mitigation that has not yet been committed to Git. Conversely, an unauthorized manual change could introduce a vulnerability or break connectivity. Investigate before choosing the convergence direction.

## Security when automating across multiple environments

IaC can hold very broad permissions across cloud and on-premises management networks. If a single pipeline uses one account with global permissions, an error in code or workflow can impact many systems. Separate identities and permissions by platform, environment, and task.

Measures to consider:

- **Dedicated identity per pipeline:** use roles or workload identities on cloud when supported; use dedicated, scoped, revocable service accounts for on-premises systems.
- **Centralized secrets:** store credentials in a secret manager or appropriate vault. Supply secrets to runners at runtime and avoid writing them into code, state outputs, or logs.
- **Least privilege:** separate read permissions for planning from apply permissions if tools and workflows permit; restrict the scope of resources an identity can modify.
- **Management network segmentation:** on-premises runners should only have necessary network paths to target APIs or devices. Avoid exposing management ports to the Internet just so a pipeline can connect.
- **Source code controls:** protect branches, workflows, and dependencies; do not expose production secrets to code from untrusted pull requests.
- **Auditing:** record code version, approvers, execution identity, plan, results, and deployment timestamp.
- **Data protection:** encrypt state and data transmitted over hybrid links; consider storage locations, retention periods, and log access permissions.

In particular, state and logs may contain internal addresses, resource identifiers, connection parameters, or sensitive data. Classify and protect them according to organizational data policies.

## Organizing CI/CD pipelines for cloud, on-premises, and hybrid

IaC pipelines must validate code, generate plans, and execute changes with the appropriate permissions in each environment. A general workflow may include:

```mermaid
flowchart TD
    A[Pull request] --> B[Format, validate, and policy check]
    B --> C[Generate plan for each stack]
    C --> D[Review diff and cross-environment dependencies]
    D --> E{Approved?}
    E -- No --> F[Edit or close request]
    F --> A
    E -- Yes --> G[Runner executes by zone and permissions]
    G --> H[Verify connectivity and service status]
    H --> I[Log, audit, and monitor drift]
```

For cloud, runners typically need access to provider APIs and secure deployment identity acquisition. For on-premises, runners may need to execute inside the management network, use proxies, internal certificates, or device-specific APIs. For hybrid, the pipeline can split into separate jobs per zone, then orchestrate execution order and pass results through controlled interfaces.

Before applying, reviewers need visibility into the target environment, resources being created or deleted, permission changes, and dependent stacks. If state or infrastructure changes after a plan was created, generate a new plan and review again. When deploying multiple stacks, determine which steps can run in parallel and which must wait for connectivity or dependent services to become ready.

Not every change can be rolled back by rerunning old code. For instance, deleting a volume, changing network topology, or replacing an appliance can cause data loss or disruption. Pipelines need backup steps, forward-fix options, maintenance windows, or recovery procedures aligned with risk level.

## Example: cloud application using an on-premises database

Suppose an enterprise deploys a web tier in the cloud while keeping its business database in a data center. IaC is divided into scopes:

| Scope | Managed resources | Responsibility |
|---|---|---|
| Cloud connectivity | VPC/VNet, subnets, gateways, VPN or dedicated connection, routes | Cloud platform team |
| On-premises network | VLANs, gateways, routes, firewalls, and access policies | Data center network team |
| Application servers | VMs or compute services, load balancers, security groups | Application platform team |
| Application configuration | Runtime, non-secret config variables, monitoring agents, and services | Application team |
| Database | Endpoints, access permissions, configuration, and backups under separate workflow | Data team |

The deployment flow can proceed as follows:

1. The cloud and network teams agree on IP ranges, routes, ports, and operational points of contact.
2. The pipeline generates plans for the cloud network and on-premises connectivity configuration. Both teams review cross-environment impacts.
3. Once connectivity is applied, the pipeline verifies routing, DNS, and policy-compliant reachability.
4. The application stack creates web compute resources and configures the database endpoint.
5. The application retrieves credentials from a secret manager, runs health checks, and verifies connectivity to the database.
6. Monitoring tracks latency, connection errors, and configuration changes on both sides.

In this example, IaC manages the infrastructure and configuration that each team controls. It does not automatically migrate database data, decide business access rights, or replace the data team's approval process. Those tasks require dedicated workflows coordinated with infrastructure changes.

## Common mistakes when scaling IaC across environments

- **Assuming all platforms have identical API capabilities:** a provider may lack attributes or not fully support a resource's lifecycle. Test read, create, update, and delete operations before putting them into critical pipelines.
- **Using an overly large state:** broad state scope increases contention, access exposure, and error blast radius. Split by environment, owner, and resource lifecycle.
- **Letting multiple tools modify the same attribute:** this creates recurring drift and obscures the source of truth. Assign clear management responsibilities.
- **Opening the management network too broadly:** runners need access to on-premises APIs, which does not mean exposing management devices to the Internet. Place runners in appropriate networks and restrict routes and ports.
- **Ignoring physical capacity:** code requests additional servers or storage capacity while the data center has no capacity left. Check cloud quotas and on-premises capacity before applying.
- **Treating hybrid as a single apply:** platforms may have independent states, permissions, and change schedules. Break into steps, identify dependencies, and handle partial states.
- **Overlooking latency and data residency:** successfully created resources do not guarantee the application meets performance requirements or data regulations. Verify data paths and storage locations.
- **Automatically reverting drift without investigation:** an overwrite can erase a valid incident mitigation. Verify the cause and approval before converging state.

## Defining an appropriate IaC scope

When starting a project, teams should inventory resources and answer the following questions:

1. Are the resources in the cloud, on-premises, or spanning both environments?
2. Who owns each resource and who has permission to change it?
3. Which APIs or automation mechanisms does the platform provide? Which attributes can the tool read and manage?
4. Which networks, identities, DNS, data, or other systems does the resource depend on?
5. Where will state be stored, who can read or write it, and how must it be backed up?
6. Where will runners execute, what must they connect to, and how do they obtain credentials?
7. In what order must changes be tested, approved, and deployed? What is the recovery plan?
8. Which tool detects drift and who is responsible for handling it?

Start with a scope that has a clear owner and manageable risk, such as the network for a testing environment or a single team's VM cluster. Once planning, review, state, security, and recovery workflows operate reliably, expand to additional stacks. For hybrid environments, test connectivity flows and cross-team coordination before automating broad-impact changes.

IaC does not require every resource to be managed by the same tool or the same pipeline. The goal is to clarify the desired state, source of truth, ownership, and how changes are controlled in each environment. When those boundaries are well designed, cloud, on-premises, and hybrid can all participate in a repeatable, traceable, and verifiable infrastructure workflow.
