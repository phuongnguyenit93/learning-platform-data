# Deploying on Physical Machines and Virtual Machines

## 1. Execution Platforms in Application Deployment

An execution platform is the infrastructure that provides the resources and environment for an application to start, receive requests, and process work. The platform determines how an application uses CPU, memory, storage, networking, the operating system, and its execution identity. In common deployment models, an application can run directly on a **physical server** or inside a **virtual machine (VM)**.

Both models provide an operating system on which to install a runtime and run an application. The primary difference lies in how hardware resources are allocated and how workloads are isolated. With a physical machine, the operating system runs directly on the hardware. With a virtual machine, a virtualization layer partitions the resources of a physical server into multiple independent logical machines; each VM has its own operating system, virtual CPU, memory, disks, and virtual network devices.

For example, a Java service can be installed directly on a physical Linux machine in a data center. That same service can also run on a Linux VM provisioned from a virtualization cluster or a cloud provider. The application artifact may be identical, but how the operating system is prepared, resources are allocated, networking and security are configured, and operations are handled will depend on the target platform.

When choosing an execution platform, the deployment team needs to answer the following questions:

- How much CPU, memory, disk space, and network bandwidth does the application require?
- Are there special requirements for hardware, latency, devices, or operating system licensing?
- What level of isolation does the workload need between applications and operational teams?
- How can the platform be scaled, replaced, or recovered when a machine fails?
- Who is responsible for patching the operating system, hypervisor, firmware, and network layer?
- How can environments be recreated consistently and changes traced?

## 2. Deploying Directly on a Physical Server

A physical server (or bare-metal server) is a computer with physical CPU, RAM, storage devices, and network interfaces. The operating system is installed directly on the machine, and then the runtime and application are installed or launched on that operating system.

~~~text
Application / service
        |
Runtime and libraries
        |
Host operating system
        |
CPU - RAM - Disk - NIC
        |
Physical server
~~~

### How Deployment Works

A deployment workflow on a physical machine typically consists of the following steps:

1. **Hardware preparation:** Select a machine with the appropriate CPU architecture, RAM capacity, storage devices, and network interface cards. Verify power supply, cooling, firmware, and hardware component replaceability.
2. **Operating system installation:** Install a supported operating system, partition disks, configure the hostname, time zone, administrative accounts, and security update mechanisms.
3. **Network and identity configuration:** Assign IP addresses or configure DHCP, DNS, routes, firewalls, certificates, and administrative access permissions.
4. **Runtime and dependency installation:** Install the JRE, .NET runtime, web server, monitoring agents, or required system libraries.
5. **Configuration and secret provisioning:** Load environment-specific parameters, grant permissions to read secrets, and validate configuration before starting.
6. **Artifact deployment:** Download the exact version from the artifact repository, verify checksums or signatures if available, install, and configure the startup command.
7. **Operational verification:** Check processes, listening ports, logs, health endpoints, dependency connectivity, and readiness to receive traffic.

This workflow can be automated using configuration management and remote deployment tools. Automation helps keep multiple machines on the same baseline configuration, reduces manual operations, and maintains a change history. However, physical hardware still needs to be managed separately: asset inventory, firmware, disk health, power supply, temperature, and machine replacement procedures.

### Advantages and Limitations

Physical machines allow direct use of hardware resources and deep control over machine configuration. This model is useful for workloads requiring consistent performance, heavy I/O, specialized devices, GPUs, or strict latency requirements. Some legacy systems are also designed to be tightly coupled to hardware or bare-metal installation models.

On the other hand, resources are often difficult to share flexibly across multiple workloads. When a machine runs only a small application, unused CPU or RAM capacity can go to waste. Scaling capacity usually requires purchasing, racking, powering, cabling, and installing new machines. If a machine fails, replacement can take time and requires a clear recovery plan.

Physical machines also do not automatically guarantee high performance or strong security. Misconfigurations, shared administrative accounts, missing patches, storage without redundancy, or unsegmented networks can still cause incidents. The operations team must manage both the hardware and the operating system.

## 3. Deploying on a Virtual Machine

A virtual machine is a computer emulated in software. The virtualization system creates logical hardware such as virtual CPUs, virtual RAM, virtual disks, and virtual network cards for each VM. A guest operating system runs inside the VM and usually does not need to know the details of the underlying physical server.

The software layer that manages virtual machines is typically called a **hypervisor** or virtual machine monitor. The hypervisor allocates resources, schedules CPUs, manages memory and virtual devices, and isolates VMs.

~~~text
VM A                         VM B
Application A                Application B
Runtime A                    Runtime B
Guest OS A                   Guest OS B
Virtual CPU/RAM/Disk/NIC     Virtual CPU/RAM/Disk/NIC
       \                         /
        \                       /
              Hypervisor
                  |
       CPU / RAM / Storage / NIC
                  |
           Physical server
~~~

The physical server running the hypervisor is called the host. The operating system inside the VM is called the guest. A single host can run multiple VMs, depending on hardware capacity, allocation policies, and actual resource utilization.

### Type 1 and Type 2 Hypervisors

There are two commonly referenced ways to deploy a hypervisor:

| Type | How It Works | Common Use Cases |
|---|---|---|
| Type 1 (bare-metal) | Runs directly on hardware or on a minimal system layer designed for virtualization | Data center server clusters, enterprise virtualization platforms, cloud infrastructure |
| Type 2 (hosted) | Runs as an application on a standard host operating system | Personal development machines, labs, OS testing |

Type 1 is typically used for server environments because it can manage resources and VM lifecycles at scale. Type 2 is convenient for learning and testing on personal machines, but it adds a host operating system layer and is generally not the default choice for large-scale production infrastructure.

### Virtual Resources

- **vCPU:** The number of logical CPUs visible to the VM. vCPUs are scheduled across physical CPU cores; allocating vCPUs to a VM does not mean each vCPU exclusively owns a physical core.
- **RAM:** Memory allocated to or limited for the VM. Memory overcommit can increase VM density, but if the host runs out of RAM, the system may need to reclaim, compress, or swap memory, degrading performance.
- **Virtual disk:** Virtual disks stored on physical storage devices or shared storage systems. Capacity, IOPS, latency, snapshot policies, and backups must be considered.
- **Virtual NIC:** Virtual network interface card connecting the VM to a virtual switch, VLAN, overlay network, or physical network.
- **Other virtual devices:** Storage controllers, consoles, system clocks, and peripheral devices provided or emulated by the hypervisor.

Resource sizing should be based on measurement and workload characteristics. Allocating too little can cause bottlenecks; allocating too much can reduce VM density and put pressure on the host cluster. In particular, it is important to monitor resources both inside the guest and physically on the host.

## 4. Deployment Lifecycle of a Virtual Machine

VMs are typically created from a prepared image or template. An image is a base operating system installation and baseline configuration; a template is a managed blueprint used to create new VMs according to a standard configuration. The operations team can maintain images with up-to-date patches, required agents, and baseline security settings.

A typical VM deployment flow:

~~~mermaid
flowchart TD
    A[Select approved image or template] --> B[Allocate vCPU, RAM, disk, and NIC]
    B --> C[Create VM on host or virtualization cluster]
    C --> D[Boot guest OS]
    D --> E[Configure identity, networking, and patches]
    E --> F[Install required runtime or agents]
    F --> G[Load configuration and secrets]
    G --> H[Deploy application artifact]
    H --> I[Verify processes and health]
    I --> J{Ready to serve?}
    J -->|Yes| K[Add VM to traffic-receiving pool]
    J -->|No| L[Diagnose, fix, or replace VM]
~~~

Key steps that need to be controlled:

1. **Select an image with clear provenance:** Verify the operating system, version, patch level, architecture, and update date. Production VMs should not be created from an image of unknown origin.
2. **Declare VM configuration:** Choose vCPU, RAM, disk size and type, networking, deployment zone, hostname, and management metadata.
3. **Provision the VM:** The hypervisor or cloud platform selects a suitable host and creates the virtual devices.
4. **Initialize the operating system:** Configure hostname, accounts or service identities, SSH or management mechanisms, DNS, routes, and time synchronization.
5. **Harden and update:** Install approved patches, disable unnecessary services, apply firewall rules, and configure auditing.
6. **Install runtime components:** Install the runtime and operational agents according to tested configurations.
7. **Deploy the application:** Download the exact artifact version, provide configuration and secrets, and start the service.
8. **Verify and put into service:** Verify processes, readiness, dependency connectivity, and business flows before adding the VM to the traffic-serving group.

Creating new VMs from a controlled template is generally much more repeatable than manually configuring individual machines. Even so, templates must be updated and audited periodically; an outdated image can carry security vulnerabilities, expired certificates, default accounts, or obsolete configurations.

### Automated Initialization with cloud-init

On many Linux platforms, `cloud-init` can execute VM initialization steps on first boot. The illustrative example below creates an administrative user and installs system packages:

~~~yaml
#cloud-config
users:
  - name: deploy
    groups: [sudo]
    shell: /bin/bash
    sudo: ["ALL=(ALL) NOPASSWD:ALL"]
packages:
  - curl
  - jq
package_update: true
~~~

This is only an example of user-data structure. In production, sudo privileges, authentication methods, package sources, and update policies must be restricted according to the organization's security standards. Do not place real passwords or private keys directly into user-data, as it may be stored in metadata or logs.

## 5. Virtual Machine Networking and Storage

Virtual machines use networking and storage provided by the hypervisor or cloud platform. These resources are part of the deployment environment and directly affect connectivity, latency, and data durability.

### Virtual Networking

A VM's virtual NIC can connect to a virtual switch, VLAN, or platform-managed virtual network. From there, the VM can communicate with other VMs, physical servers, load balancers, databases, or the Internet according to granted policies.

Items to verify during deployment:

- IP address, subnet, gateway, and DNS are assigned correctly.
- Security groups, firewalls, or network policies open only the required traffic flows.
- Routes to databases, registries, monitoring services, and management systems work properly.
- Hostnames and DNS records are managed consistently when VMs are replaced.
- IP addresses, machine identities, and certificates are handled properly when cloning or restoring VMs.

Do not assume two VMs on the same host can always communicate with each other. Network policies may isolate them by subnet, security group, VLAN, or firewall rules. Conversely, placing many VMs on the same flat network without segmentation can increase the blast radius if one VM is compromised.

### Virtual Storage

A virtual disk can be a file on a datastore, a volume on a SAN/NAS system, or a cloud-provided block volume. These options vary in latency, IOPS, scalability, and durability.

When designing storage, distinguish between:

- **Capacity:** The total space the VM is permitted to use.
- **Performance:** IOPS, throughput, and latency of the workload.
- **Durability:** Whether data is replicated or protected when a device fails.
- **Snapshot:** A point-in-time disk state, useful for certain short-term recovery operations.
- **Backup:** Copies managed under retention and recovery policies, typically independent of the VM lifecycle.

A snapshot should not be treated as the sole backup. Snapshots may depend on the original datastore and increase costs or degrade performance if retained too long. For databases or applications with continuous writes, an application-consistent or data-consistent backup mechanism is needed, along with a tested restore procedure.

## 6. Managing Images, Templates, and Machine Configuration

The quality of the base image affects every VM created from it. A good image management workflow typically includes the following steps:

1. Select an official source image and verify its signature or checksum if supported by the platform.
2. Install OS updates and approved agents.
3. Apply a security baseline and remove unnecessary packages and services.
4. Do not store secrets, private keys, tokens, or personal data in shared images.
5. Remove machine identity and unique identifying data before capturing a template, following OS guidelines.
6. Test boot capability, network connectivity, updates, monitoring, and artifact deployment.
7. Tag the version, creation date, source image, approver, and review expiration date.
8. Deprecate or retire old images when support ends or they no longer meet standards.

A common mistake is cloning a fully configured VM without refreshing its machine identity. Clones may share the same machine ID, SSH host key, certificates, hostname, or agent identity. This causes conflicts in DNS, configuration management, monitoring, and access control. Standard images must be generalized using the proper OS mechanism before creating a template.

It is also important to distinguish an **OS image** from an **application artifact**. The OS image/template forms the VM foundation; the application artifact is the software version deployed onto the VM. These two have different lifecycles and owners. Updating an application does not necessarily require rebuilding the template, whereas applying OS patches may require building and testing a new base image.

## 7. Scaling and Availability

Physical machines and virtual machines scale differently. With physical machines, scaling typically requires adding machines or upgrading hardware. With VMs, you can increase the resources of an existing VM (vertical scaling) or create additional VMs to distribute load (horizontal scaling), if the application supports it.

| Scaling Approach | How It Is Done | Points to Consider |
|---|---|---|
| Vertical scaling | Increase vCPU, RAM, or disk capacity/performance of a VM | Bounded by host capacity, may require a reboot, and still has a single point of failure |
| Horizontal scaling | Create additional VMs and distribute requests via a load balancer | Application must support multiple replicas; configuration and data must remain consistent |
| Adding physical machines | Provision additional servers and deploy workloads onto new machines | Procurement, installation, network cabling, and maintenance lead times |

VMs can support availability mechanisms such as restarting on another host, live migration, or distributing VMs across multiple hosts. These capabilities depend on the platform, storage/network configuration, and operational policies; do not assume VMs are automatically highly available.

To prevent a single host from becoming a single point of failure, critical VMs should be distributed across multiple hosts or appropriate failure domains. If all application replicas reside on one host, a single hardware failure can take down all replicas. Similarly, multiple VMs on different hosts that depend on a single datastore or a single switch can still suffer a shared outage.

Live migration moves a running VM from one host to another with minimized disruption. It is useful for host maintenance or load balancing, but it does not replace backups and does not protect against all failure modes. Migration requires CPU, network, storage, and hypervisor version compatibility as dictated by the platform.

## 8. Security and Operational Responsibilities

Physical machines and VMs have different responsibility boundaries. With self-managed bare metal, the infrastructure team is typically responsible for hardware, firmware, operating system, and applications. With VMs on a cloud platform, the provider typically manages the data center, physical servers, and part of the virtualization layer; the customer remains responsible for the guest OS, network configuration, identities, data, and applications according to the chosen service model.

Key measures include:

- **Access governance:** Use individual accounts or service identities, MFA for administrative access, and least-privilege permissions.
- **Patching:** Patch the guest OS, runtimes, agents, and hypervisor according to each party's responsibilities.
- **Network segmentation:** Restrict management traffic, application traffic, and data traffic flows.
- **Data protection:** Encrypt data at rest and in transit where appropriate; manage keys and backups independently.
- **Monitoring:** Collect OS logs, hypervisor events, resource metrics, and administrative activities.
- **Inventory:** Track the owner, purpose, environment, version, location, and expiration date of each machine.
- **Secure decommissioning:** Revoke permissions and wipe or destroy data according to policy when a VM or physical machine is retired.

Virtualization provides a useful isolation boundary between VMs, but it does not eliminate all risks. A misconfigured hypervisor, a compromised administrative account, or a vulnerability in the virtualization layer can affect multiple VMs on the same host. Therefore, the hypervisor, management plane, and administrative systems must be protected as critical infrastructure components.

## 9. Comparing Physical Machines and Virtual Machines

| Criterion | Physical Machine | Virtual Machine |
|---|---|---|
| Resource allocation | Tied directly to the machine's hardware | Logical resources allocated from the host by the hypervisor |
| Isolation | Depends on the operating system and machine configuration | Has a dedicated VM boundary managed by the hypervisor |
| Workload density | Often less flexible when sharing a machine | Can run multiple VMs on a single host |
| Scaling | Usually requires adding or upgrading hardware | Can resize configurations or spin up new VMs faster |
| Performance | Avoids part of the virtualization overhead | Has overhead and resource contention depending on workload/platform |
| Workload mobility | Requires migrating applications and data | Can support live migration or recreating VMs from templates |
| Lifecycle management | Includes hardware, firmware, and OS | Includes VM, guest OS, and virtualization layer per responsibility split |
| Suitable use cases | Specialized I/O or hardware, workloads requiring direct hardware control | Shared infrastructure, environments needing fast provisioning and standardization |

Neither model is universally better. Physical machines are suitable when hardware, performance, or policy requirements make virtualization unsuitable. VMs are suitable when resource sharing, rapid environment provisioning, standardization, and independent workload management are needed. Many organizations combine both: VMs for most standard services and bare metal for specialized workloads.

## 10. Example: Deploying an API Service on VMs

An operations team needs to run the `inventory-api` service in production. They select a patched and tested Linux image and create two VMs on two different hosts, each with 4 vCPUs, 8 GB of RAM, and a data volume sized for the application. The two VMs are placed in an application subnet that only allows HTTP traffic from the load balancer and connections to the database on an approved port.

The deployment pipeline executes the following steps:

1. Verify the approved VM image and template, and validate the CPU/RAM/disk/network configuration.
2. Create the VMs, assign unique hostnames and identities, and apply patches and the security baseline.
3. Install the runtime, logging/metrics agents, and configure the service manager.
4. Download the same tested `inventory-api` artifact and verify its digest.
5. Fetch production configuration and secrets from the corresponding management system.
6. Start the service on each VM, then verify readiness and database connectivity.
7. Add a VM to the load balancer backend pool only after it passes verification checks.
8. Monitor error rate, latency, CPU, RAM, and disk usage after shifting traffic.

When an upgrade is needed, the team can create new VMs from an updated template, deploy the new application version, verify them, and sequentially replace the old VMs in the backend pool. This approach reduces reliance on modifying a live serving machine in place and makes it easier to fall back to the old VMs during the transition window. If the application stores state locally on the VM disk, the team must handle data synchronization or migration before replacing machines; a stateless design or storing state in shared data services generally makes VM replacement much simpler.

## 11. Common Issues and Troubleshooting

| Symptom | Possible Causes | How to Check |
|---|---|---|
| VM fails to boot | Corrupted image, wrong firmware/boot configuration, insufficient host resources | Check console output, boot mode, hypervisor events, and datastore status |
| VM boots but has no network access | Wrong virtual NIC, VLAN, route, IP, DNS, or firewall rules | Check guest configuration, virtual switch, security groups, and network flows |
| Application is slow despite low guest CPU | Host CPU contention, storage latency, or I/O throttling | Compare guest metrics with host, datastore, and network metrics |
| VM runs out of disk space | Full virtual disk, rapidly growing logs, or unexpanded filesystem | Check filesystem usage, volume capacity, log rotation, and snapshots |
| Cloned VMs have duplicate identities | Template was not generalized or initialization workflow missed a step | Check machine ID, hostname, SSH host keys, certificates, and agent identities |
| New VM is running but receives no traffic | Readiness check failing, wrong backend pool, or misconfigured health check | Check health endpoint, load balancer configuration, and application logs |
| Snapshot restore causes data errors | Inconsistent snapshot or dependency on external system state | Verify snapshot procedure, application backup, and restore capabilities |

Troubleshooting should proceed from the bottom up: host and hypervisor health, VM resources, guest OS, networking and storage, runtime, configuration, application processes, and finally health checks and traffic flow. This layered approach helps pinpoint whether the fault lies in the infrastructure or the application.

## 12. Pre-Service Readiness Checklist

- [ ] Physical machine or virtualization host meets hardware requirements and has health monitoring enabled.
- [ ] Image/template has clear provenance, version, and patch status.
- [ ] vCPU, RAM, disk, and NIC are provisioned appropriately for expected load.
- [ ] Guest OS has a unique hostname, machine identity, and machine-specific accounts.
- [ ] Administrative permissions, firewall, DNS, routes, and network segmentation are verified.
- [ ] Runtime, monitoring agents, and service configurations are installed according to standards.
- [ ] Application artifact is the exact version, traceable, and integrity-checked.
- [ ] Secrets are retrieved from an appropriate management source and not baked into the image.
- [ ] Backups, snapshots, and restore procedures are clearly distinguished and tested for their intended purpose.
- [ ] Health checks, logs, metrics, alerts, and machine replacement procedures are ready.

The execution platform is the bridge between the software artifact and real infrastructure. Understanding physical machines, virtual machines, hypervisors, virtual resources, images, and the VM lifecycle helps deployment teams choose the right runtime environment, standardize provisioning, and diagnose issues layer by layer. These principles also serve as the foundation for understanding other execution models such as containers, orchestration platforms, and managed cloud services.
