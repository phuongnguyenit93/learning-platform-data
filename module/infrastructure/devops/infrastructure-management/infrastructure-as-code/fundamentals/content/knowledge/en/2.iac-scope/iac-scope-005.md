# Compute, Networking, Storage, DNS, and Access Control in the IaC Model

Infrastructure as Code (IaC) can manage many layers of a technology environment: compute provides processing capacity, networking connects components, storage holds data, DNS routes domain names, and access control determines who or which service is permitted to act. When bringing these components into IaC, teams must clearly define which resources fall under management scope, who owns their lifecycle, and how components depend on one another.

IaC scope is not just a list of services a tool can create. It is also the boundary of responsibility between configuration code, execution tools, target platforms, and other processes operating the system. A well-defined scope ensures environments are reproducible, changes are reviewable, and resources are not unintentionally managed by multiple systems simultaneously.

## 1. Defining the scope of infrastructure managed by IaC

An IaC model typically describes resources with relatively clear lifecycles that are managed through a platform's API or control interface. Scope can include cloud resources, network devices, data center servers, Kubernetes clusters, or SaaS services with appropriate providers.

Before writing configuration, teams should answer four questions:

1. **Which resources need to be managed?** Specify the exact resource types, attributes, and environments—such as application VMs, private subnets, log buckets, DNS records, and service roles.
2. **Who is responsible for the lifecycle?** Choose a single primary management source for each resource to prevent Terraform, Ansible, scripts, and manual actions from modifying the same attribute.
3. **How far can the tool manage?** Check whether the provider or API supports create, read, update, delete, and import operations. A service may only support part of the lifecycle.
4. **Where is the boundary with other systems?** Distinguish infrastructure configuration from application deployment, business data, human user identities, and day-to-day operational activities.

Scope can vary by organization. A platform team may manage shared VPCs, subnets, firewalls, and DNS; an application team manages its own servers, buckets, and application-specific DNS records. What matters is that responsibilities are documented and teams coordinate through clear outputs, interfaces, or contracts.

## 2. Compute and processing capacity

In IaC, the compute layer typically includes virtual machines, autoscaling groups, node pools, bare-metal server configurations, or compute resources offered by cloud providers. Code can describe:

- Machine type, count, deployment region, or availability zone.
- Operating system image, CPU, and memory sizing.
- Administrative access keys or mechanisms supported by the platform.
- Attached disks, network interfaces, subnets, and security groups.
- Metadata, tags, start/stop schedules, and autoscaling policies.
- Associations with load balancers, roles, or service accounts.

One distinction to establish is **server infrastructure** versus **configuration inside the operating system**. IaC can create the machine, select the image, attach disks, and provide initialization data. Installing packages, creating config files, managing services, or updating OS users can be handled by cloud-init, Ansible, a configuration management tool, or a standardized image.

This boundary is not fixed for every organization. Teams may use user data or cloud-init for brief initialization steps, but should avoid having multiple tools share ownership of a single OS configuration. If servers are recreated frequently, immutable images pre-packaged with the application and dependencies can make reproduction more predictable.

When describing servers, lifecycle behavior must also be considered. For example, changing an instance type may update in place or require replacement depending on the platform. Replacing a server can lose data on ephemeral disks, change IP addresses, or cause disruption if the system lacks multiple replicas. The IaC plan must be reviewed alongside those impacts.

## 3. Networking and connectivity between components

Networking determines along which paths and through which ports resources can communicate with each other. This is typically one of the foundational layers created before deploying servers or services.

Common network resources include:

| Resource group | Examples | Role in the environment |
|---|---|---|
| Private network | VPC, VNet, virtual network | Creates an address space and network boundary |
| Network segmentation | Subnets, subnet route associations | Separates deployment tiers or trust zones |
| Routing | Route tables, internet gateways, NAT gateways | Determines traffic paths |
| Traffic control | Security groups, network ACLs, firewall rules | Restricts source, destination, protocol, and port |
| Inter-network connectivity | Peering, VPN, transit gateways | Connects networks across environments or sites |
| Load balancing | Load balancers, listeners, target groups | Distributes requests to appropriate targets |

When managing networking with IaC, clarify CIDR blocks, routing rules, public and private zones, ingress/egress flows, and relationships between networks. Avoid declaring overly broad access rules just to make an application connect; identify required flows and restrict by source, destination, and port.

Network resources often have dependency relationships. A subnet requires a parent network; a route table must be associated with a subnet; a server needs a network interface in a subnet; a load balancer requires listeners and target groups. Use references between resources in code so the tool determines execution order, rather than copying mutable identifiers across multiple places.

Not every network flow is represented as an IaC resource. DNS, external firewall policies, telecom provider links, or rules on devices lacking providers may fall outside scope. Teams should document external dependencies to avoid assuming IaC deployment automatically establishes end-to-end connectivity.

## 4. Storage and data lifecycle

IaC can create and configure storage services, such as:

- **Object storage:** buckets or containers for storing logs, backups, static files, and data objects.
- **Block storage:** volumes attached to virtual machines or servers.
- **File storage:** shared filesystems accessed over network protocols.
- **Database storage:** managed database services, including capacity configuration, backups, and recovery capabilities.

Managed attributes typically include capacity or storage class, data residency region, encryption, versioning, lifecycle policies, access permissions, retention, and backup settings. Teams must define durability, recoverability, retention duration, and data location requirements before selecting a resource type.

An important distinction is **storage resources** versus **data contents**. IaC is usually well-suited for creating buckets, volumes, database instances, encryption policies, or backup configurations. Business data, continuously changing records, and file contents are typically written by applications or data workflows. Recreating a storage resource should not be equated with recreating the data inside it.

Deleting or replacing a storage resource can cause data loss or render a service unavailable. For critical resources, set up deletion protection policies, backups, and recovery procedures. Some platforms provide options to prevent deletion or retain data upon resource destruction; check the specific behavior of the provider and service.

## 5. DNS and service naming

DNS maps domain names or hostnames to routing information such as IP addresses, target names, or service records. In an IaC model, DNS typically includes:

- Hosted zones or equivalent DNS zones.
- A, AAAA, CNAME, TXT, MX, SRV records and other provider-supported types.
- Alias or records pointing to load balancers, CDNs, or service endpoints.
- TTL, routing policies, health checks, or region-based routing mechanisms.

For example, an application might be accessed via app.example.com, while a DNS record points to a load balancer. When IaC creates both the load balancer and the DNS record, express the relationship between them so the record uses the right target name or output address.

DNS also has ownership boundaries. Domain registrar, authoritative DNS servers, hosted zones, and records are related concepts but not identical. One team may manage records inside a hosted zone without managing domain registration or renewal. If nameservers at the registrar do not point to the zone managed by IaC, records created in that zone may have no effect for external resolvers.

When modifying DNS, account for TTL and propagation time due to resolver caching. Successfully updating configuration on the platform does not guarantee every client sees the new value immediately. For changes affecting live traffic, teams should plan the cutover and have an appropriate rollback method.

## 6. Access control and identity

The access control layer determines who or which service is allowed to create, read, modify, or delete resources. In IaC, teams can manage:

- IAM roles, policies, groups, and bindings.
- Workload or service account permissions.
- Trust relationships allowing an identity to assume a role.
- Access policies for buckets, databases, secrets, or network resources.
- Administrative permissions by environment and account or project boundaries.

Permission models should follow least privilege: grant the exact actions, exact resources, and appropriate time bounds or conditions where supported by the platform. Separate CI/CD deployment identities from personal accounts; use roles or workload identities instead of long-lived access keys if the platform permits.

Source code can contain policy definitions, but should not contain actual passwords, private keys, tokens, or secrets. Secret values must be retrieved from a secret manager or credential provisioning system at runtime. Control read access to state because some providers may store sensitive attributes in state even if they do not appear explicitly in configuration files.

Human identity management may belong to an Identity Provider (IdP) or a central identity administration team. An application's IaC typically only needs to manage roles and permissions used by workloads, or configure bindings to groups owned by the IdP. Before managing users and groups directly with IaC, identify the authoritative data source to avoid conflicting with organizational provisioning workflows.

## 7. Dependencies across resource layers

Compute, networking, storage, DNS, and access control form an interconnected system. For example, a simple web application may require a private network, subnets, firewall rules, servers, a role to write to a log bucket, and a DNS record pointing to a load balancer.

~~~mermaid
flowchart TD
    A["Private network / VPC"] --> B["Subnets and routing"]
    B --> C["Application servers"]
    B --> D["Load balancer"]
    E["Firewall rules"] --> C
    E --> D
    F["IAM role / policy"] --> C
    G["Log storage bucket"] --> H["Storage policy"]
    C --> G
    D --> I["DNS record"]
    J["Hosted zone"] --> I
~~~

When organizing configurations, resources can be grouped by platform layer or by service. Either way, references and outputs must clearly express relationships. For example:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.application_subnet_cidr
}

resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = var.application_instance_type
  subnet_id     = aws_subnet.application.id
}
~~~

In the snippet, the subnet references the VPC and the instance references the subnet. Terraform can infer creation order from these references. The example only illustrates dependency relationships; an actual deployment configuration also needs to specify providers, authentication, network rules, valid images, and other required attributes.

Some dependencies sit outside the tool's graph, such as a DNS zone managed by another team or permissions granted by an IdP. In that case, pass outputs through variables, data sources, or controlled handoff interfaces, while clearly documenting prerequisites and owners.

## 8. Separating tools and ownership

There is no rule that a single tool must manage everything. Terraform or OpenTofu can manage foundational resources via providers; Ansible can configure the operating system; Helm or Kubernetes deployment tools can manage application resources inside the cluster. What must be avoided is two tools treating the same resource or the same attribute as their source of truth.

A simple boundary table can help teams align:

| Scope | Tasks IaC typically handles | Boundaries to define |
|---|---|---|
| Compute | Machine creation, image, size, disks, NICs, metadata | Which tool manages OS configuration and application deployment |
| Networking | VPC/VNet, subnets, routes, firewalls, load balancers | External traffic flows, devices without providers, and rules owned by the network team |
| Storage | Creating buckets, volumes, database services, encryption, retention | Data contents, migrations, and business operations |
| DNS | Zones, records, aliases, TTL, health checks | Registrar, nameserver delegation, and shared zones |
| Access control | Roles, policies, service identities, resource bindings | IdP, human account lifecycle, and secret storage |

For each resource, record the owner, environment, management tool, corresponding backend/state, and change procedure. When bringing existing resources under IaC, check import capabilities and bring the resource into state following the tool's guidance. Do not create a new duplicate resource alongside an existing one simply because the configuration does not declare it yet.

## 9. Applying IaC scope in a practical example

Suppose a team needs to deploy an internal web application. The IaC scope can be divided as follows:

1. **Network foundation:** create a private network, application subnets, routes, and firewalls allowing only required traffic.
2. **Compute capacity:** create servers or an instance group, attach to subnets, attach service roles, and configure health checks.
3. **Storage:** create a bucket for logs, enable encryption, versioning, and appropriate lifecycle policies.
4. **DNS:** create an application hostname record pointing to the load balancer in a team-owned hosted zone.
5. **Access control:** grant the servers a role allowing only writing logs to the bucket; grant separate deployment permissions for the pipeline.

The pipeline can validate configuration, generate a plan, and require approval before applying. After deployment, the team verifies that servers are healthy, the load balancer receives passing health checks, the bucket has data protection settings, and DNS resolves to the intended target. Verifying actual connectivity catches cases where individual resources were created successfully yet the links between them remain misconfigured.

If the shared network is managed by a platform team, the application team might receive only the VPC and subnet IDs through an agreed interface. The application team manages its own servers, buckets, roles, and DNS records in a delegated zone. This split clarifies change permissions and reduces the risk of one team accidentally modifying another team's foundational resources.

## 10. Principles for expanding management scope

- **Start from ownership boundaries:** determine which team is responsible for each resource and attribute before bringing it into state.
- **Prefer supported APIs and providers:** test read, create, update, delete, and import capabilities to know what the tool can genuinely manage.
- **Express dependencies via references:** use controlled outputs and inputs across module or team boundaries.
- **Protect resources containing data:** review backups, retention, encryption, deletion prevention, and replacement impacts before applying a plan.
- **Limit execution identity permissions:** separate read/plan and apply permissions where workflows allow; use appropriate service identities and manage secrets safely.
- **Manage shared resources carefully:** separate ownership of DNS zones, networks, IAM, and state to prevent multiple teams from overwriting configurations.
- **Verify end-to-end links:** check network paths, access permissions, DNS, and data read/write capability after deployment.

Well-defined IaC scope helps teams know exactly which resources are described, which tool is responsible for execution, and which system serves as the source of actual state. When compute, networking, storage, DNS, and access control layers are delineated alongside their dependencies, infrastructure can be reproduced and changed more consistently.
