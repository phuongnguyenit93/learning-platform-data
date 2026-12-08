# Service Groups and the Shared Responsibility Model on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Classify Alibaba Cloud services by compute, networking, storage, data, container/serverless, event integration, security, operations, and cost needs.
2. Explain the differences in self-management effort among virtual machines, managed services, and serverless.
3. Identify Alibaba Cloud's responsibilities and the customer's responsibilities for each layer in an application architecture.
4. Propose measures to protect accounts, networks, applications, and data, while establishing monitoring and cost control.
5. Analyze a misconfiguration scenario and identify which party must act, how to remediate it, and how to verify the fix.

## 1. From Application Needs to Cloud Service Groups

Alibaba Cloud offers many services that can be combined into a system: servers running application code, private networks connecting components, file storage, databases, event-processing systems, monitoring tools, and access management. A real-world system rarely uses only a single service.

For example, an online store needs to serve APIs, store orders, hold product images, process background tasks, and detect incidents. Each need corresponds to a different service group.

| Need Category | Representative Alibaba Cloud Services | Primary Role | Selection Questions |
| --- | --- | --- | --- |
| Identity and resource organization | **Resource Access Management (RAM)**, Resource Groups | Manage users, roles, access policies, and resource groups | Who is allowed to create, modify, view, and delete resources? |
| Virtual machine compute | **Elastic Compute Service (ECS)** | Provide virtual machines with CPU, memory, OS, and disk configurations | Do you need control over the operating system and runtime environment? |
| Scaling and traffic distribution | **Auto Scaling**, **Server Load Balancer** (ALB/NLB/CLB depending on the case) | Distribute traffic and adjust compute capacity based on load | How does the system handle traffic spikes or the failure of a machine? |
| Private networking and connectivity | **Virtual Private Cloud (VPC)**, vSwitch, security groups, NAT Gateway, VPN Gateway | Segment networks, route traffic, and control inbound/outbound connectivity | Which components need Internet access, and which only need private networking? |
| Object storage | **Object Storage Service (OSS)** | Store images, documents, backups, and static objects | Do you need object access via APIs and bucket policies? |
| Disks and file systems | Elastic Block Storage (cloud disks), **Apsara File Storage NAS** | Block storage for virtual machines or shared directories | Does the application need attached disks or a shared file system? |
| Relational databases | **ApsaraDB RDS**, **PolarDB** | Provide managed databases | What relational, transactional, and backup/recovery requirements does the data have? |
| Caching and other data stores | **Tair (Redis-compatible)**, Tablestore | Caching, key-value data, and specialized access patterns | Does the data require very low latency or a NoSQL model? |
| Containerized applications | **Container Service for Kubernetes (ACK)** | Orchestrate the lifecycle of Kubernetes workloads | Does the team need Kubernetes and cluster-level control? |
| Managed application deployment | **Serverless App Engine (SAE)** | Run applications while reducing infrastructure administration | Do you want to focus on the application and its deployment lifecycle? |
| Event-driven functions | **Function Compute (FC)** | Run code on demand or via configured triggers | Does the task fit event triggers, execution duration, and function limits? |
| Integration and messaging | **EventBridge**, ApsaraMQ, Simple Message Queue | Connect components using events and messages | Do you need asynchronous processing, queuing, or event distribution? |
| Observability and auditing | **CloudMonitor**, **Simple Log Service (SLS)**, **ActionTrail**, Cloud Config | Collect metrics, logs, action history, and configuration state | When an incident occurs, is there data to detect and trace it? |
| Specialized security | **Security Center**, **Key Management Service (KMS)**, Cloud Firewall, WAF | Threat detection, key management, network and web protection | What additional control layers are needed based on risk level? |
| Cost management | **Expenses and Costs**, Budget Management, cost allocation tags | Track spending, allocate costs, and set alerts | Who bears the cost, what is the budget, and when do alerts trigger? |

**Note:** This is an orientation map, not a catalog of every product. Availability, edition names, pricing, limits, and features can vary by region, service version, and time. Always verify details for the intended deployment region.

### 1.1. How Do Service Groups Work Together?

Imagine a purchase request passing through these steps:

1. The user calls an API over HTTPS.
2. A load balancer forwards the request to one or more application instances running on ECS, ACK, or SAE.
3. The application queries ApsaraDB RDS to save the order and read product information.
4. Product images reside in OSS, with read permissions granted as needed.
5. An order-creation event can be sent to a messaging system to process emails, reports, or background tasks using Function Compute.
6. CloudMonitor, SLS, and ActionTrail help detect errors, track performance, and audit administrative activities.

These steps show **application services** and **governance/management services** coexisting. A system that is able to run may still be unprotected or unsafe to operate.

### 1.2. Region, Availability Zone, and High-Availability Architecture

- **Region** is the geographic area where resources are deployed. Choosing a Region affects latency, where data is stored, available service types, and cost.
- **Availability Zone (AZ)** is a relatively independent infrastructure domain inside a Region. Distributing workloads across multiple AZs, when supported by the service, reduces dependence on a single AZ.
- A service having backup, replica, or multi-AZ features **does not mean** the application is automatically resilient. You must design connectivity, failover, data recovery, and real-world testing.

When choosing a Region and AZs, check all three factors: **user requirements**, **product availability**, and **system recovery targets**.

## 2. Service Usage Models Determine Operational Effort

The same API-serving problem can be implemented on ECS, ACK, SAE, or FC. The key difference is how much you must configure and maintain yourself.

| Model / Representative | Provider Primarily Manages | User Still Manages | Suitable When |
| --- | --- | --- | --- |
| **IaaS – ECS** | Data centers, physical servers, virtualization layer, and infrastructure services | Guest OS, security updates, middleware, application code, permissions, data, and configured networking | You need OS control or custom software installation |
| **Managed database – ApsaraDB RDS** | Underlying storage and database operations within product/edition scope | DB accounts, permissions, schemas, queries, allowlists, data policies, and restore verification | You want to reduce the effort of building and operating a DB |
| **Managed containers – ACK** | Infrastructure and control plane depending on cluster type | Container images, applications, Kubernetes permissions, workload networking; node updates depend on node pool/cluster type | You need Kubernetes orchestration capabilities |
| **Serverless apps/functions – SAE/FC** | More of the infrastructure and execution environment | Code, dependencies, configuration, access permissions, triggers, data, and business security | You want to minimize server management and prioritize deployment and scaling |

Two misconceptions to avoid:

- **Serverless does not mean there are no servers.** The provider manages more server layers; the application team remains responsible for code behavior and configuration.
- **Managed does not mean secure by default in every scenario.** A service may be well protected at the infrastructure layer, yet data can still be exposed if the user misconfigures public access permissions.

Deciding which model to use is a trade-off among **control**, **operational overhead**, **scalability**, **technical fit**, and **total cost**.

## 3. Shared Responsibility Model

On Alibaba Cloud, security is divided into two scopes:

- **Security of the cloud:** Alibaba Cloud is responsible for protecting the infrastructure and underlying platform it operates, such as physical facilities, hardware, the virtualization layer, and the managed components of each service.
- **Security in the cloud:** The customer is responsible for using services securely, including configuring resources, managing permissions, and protecting source code, data, and operational processes.

This boundary **varies by service and deployment model**. Alibaba Cloud Well-Architected documentation also distinguishes:

1. **Inherited controls:** The customer inherits controls operated by the provider, such as physical access controls.
2. **Shared controls:** Both parties implement controls in the layers they own, such as patch management or configuration.
3. **Customer-specific controls:** The customer designs and implements these themselves, such as business data classification and access approval.

### 3.1. Layer-by-Layer Responsibility Matrix

| Layer / Activity | Alibaba Cloud | Customer | Verification Example |
| --- | --- | --- | --- |
| Data center security, power, and hardware | Protects and operates | Selects a Region matching organizational requirements | Scope of responsibility documentation and data residency requirements |
| Network infrastructure and underlying virtualization | Operates the base layer | Selects products and designs workload network topology | VPC, vSwitch, connectivity, and data flow diagrams |
| User-configured network resources | Provides VPC, security groups, and enforcement mechanisms | Sets routes, ACLs/rules, port restrictions, public/private connectivity | Review rules and test connections from permitted and denied sources |
| Operating system on ECS | Protects physical and virtualization layers | Updates and hardens guest OS, software packages, and services running on the host | Patch and instance vulnerability reports |
| Managed service OS/platform | Maintains managed components per service | Selects configuration, version, or maintenance window when optional; monitors notices | Check product-specific maintenance policies |
| Identity, authentication, and authorization | Provides RAM, authentication mechanisms, and protection features | Creates users/roles, enables MFA, enforces least-privilege policies, manages credential lifecycle | Review permissions and test with a low-privilege account |
| Application code and supply chain | Provides execution environment per service agreement | Controls code, dependencies, images, secrets, testing, and releases | SAST/SCA, image scanning, environment variable checks |
| Data and encryption | Provides product storage, transit, and key management capabilities | Classifies data, enables/configures encryption, selects keys, and restricts read/write access | Re-read bucket/DB/key policies and test access |
| Backup, recovery, and business continuity | Provides backup/replication/failover features per tier | Chooses schedule, retention, RPO/RTO, verifies restoration, and designs DR | Perform test restore to an isolated environment; measure time and data loss |
| Observability, auditing, and incident response | Provides corresponding metrics, logs, and alerting services | Enables and retains required logs, sets alerts, restricts log access, handles incidents | Simulate a fault event and verify traceability |
| Usage costs | Provides billing mechanisms, invoices, and cost-viewing tools | Provisions appropriately sized resources, removes unused resources, sets budgets/alerts | Analyze bills by product, Region, project, and tag |

**Key principle:** Having a tool available is different from having it configured properly. For example, CloudMonitor may provide metrics, yet alerts still need to be created; OSS has a Block Public Access feature, yet settings and policies still need to be checked; RDS supports backups, yet the user must verify whether those backups meet RPO/RTO.

## 4. Delineating Responsibilities Across Representative Services

### 4.1. ECS – High Control Comes with More Responsibility

Alibaba Cloud protects the physical hosts, virtualization infrastructure, underlying network, and ECS control plane. When creating an ECS instance, the customer owns decisions inside the guest OS and application:

- Installing and updating the OS, libraries, runtime, and web server.
- Designing security groups by source, destination, port, and least-privilege principles.
- Securing SSH/RDP, not exposing administrative ports to the Internet without a controlled requirement.
- Managing roles, credentials, SSH keys, secrets, and data access permissions.
- Designing snapshots/backups and monitoring CPU, memory, disk errors, and application logs.

**Scenario:** An API is exploited through an outdated framework version on ECS. The provider protected the infrastructure layer, but updating dependencies and patching the API belong to the application team. If at the same time a security group opens administrative ports to all IPs, narrowing the rules is also the resource administrator's responsibility.

### 4.2. OSS – Infrastructure Durability Does Not Replace Access Policies

OSS provides the object storage platform; the customer still decides:

- Which buckets hold private data and which hold public content.
- Permissions via RAM policies, bucket policies, ACLs, and **Block Public Access**.
- How downloads are authorized, data encryption, versioning, lifecycle policies, and recovery.
- How storage volume, requests, transfer traffic, and costs are monitored.

**Scenario:** A bucket containing customer ID document images is configured as public. This is a **security in the cloud** error caused by the customer's access policy. The remediation path is to disable public access, review ACLs/policies, check who accessed the objects, and execute the incident response procedure.

For sensitive data that does not require anonymous access, keep Block Public Access enabled, keep the bucket private, and use RAM roles with scoped permissions for applications that need access. Do not treat CORS as a substitute for authentication and authorization.

### 4.3. ApsaraDB RDS – Managed, Yet Still Involves Business Decisions

The RDS service handles many database platform tasks according to the selected product scope and configuration. The customer still must:

- Control DB accounts and per-application permissions, avoiding administrative privileges for routine tasks.
- Design schemas, indexes, queries, transactions, and manage migrations.
- Configure DB networking, restrict connection sources, and protect credentials.
- Select and verify backup features, retention periods, restoration, capacity monitoring, and performance.
- Track version upgrade requirements or configuration changes that the service tier does not handle automatically.

**Scenario:** An application accidentally drops a data table. Even though the database service is operating normally, the deployment team needs to know to what point in time it can recover and whether a tested restoration procedure exists.

### 4.4. ACK – Managing Kubernetes Does Not Mean Managing Every Workload

With ACK managed clusters, Alibaba Cloud manages and protects the control plane and corresponding infrastructure. The customer is responsible for:

- Container images, dependencies, and process privileges inside containers.
- Kubernetes RBAC, ServiceAccounts, secrets, network policies, and service exposure.
- Configuration, updates, and patching of nodes or node pools depending on the selected cluster type and management mode.
- Workload resources, scalability, application backups, and error observability.

With serverless or managed node pool options, node maintenance responsibilities may shift further toward the provider. **Do not apply the exact same responsibility matrix to every ACK cluster type**; read the specific documentation for the cluster and node pool in use.

### 4.5. Function Compute – Code and Events Remain Under User Control

Function Compute provides an on-demand, auto-scaling execution environment without self-managing servers to run functions. The customer still needs to:

- Validate function logic and libraries, especially input data received from events.
- Use a RAM role with least privilege so the function can call OSS, RDS, or other services; avoid embedding static AccessKeys in code.
- Configure triggers, timeouts, concurrency, networking, retries, and business-appropriate limits.
- Monitor errors, invocation counts, execution duration, and costs.

**Scenario:** A thumbnail-generation function can access every bucket in the account because its role is overly broad. The permission scope granted by the customer creates the risk, even though the function execution environment is operated by the provider.

### 4.6. Quick Comparison of the Same Responsibility Type

| Activity | ECS | RDS | ACK Managed | Function Compute |
| --- | --- | --- | --- | --- |
| Physical infrastructure protection | Alibaba Cloud | Alibaba Cloud | Alibaba Cloud | Alibaba Cloud |
| Guest OS / managed platform patching | Customer patches guest OS | Alibaba Cloud operates managed parts; customer monitors config/versions | Depends on control plane, node pool, and cluster type | Alibaba Cloud operates infrastructure and runtime within service scope |
| Fixing application code and dependencies | Customer | Customer for applications using the DB | Customer for containers/images | Customer for functions |
| Configuring permissions and business data | Customer | Customer | Customer | Customer |
| Creating alerts and response procedures | Customer | Customer | Customer | Customer |

## 5. Architecture Example: E-Commerce App with Event Processing

Suppose a team builds an e-commerce site with an ordering API and product image processing. A reference architecture option:

~~~mermaid
flowchart LR
    U["Users"] --> W["WAF (optional)"]
    W --> ALB["ALB: HTTPS"]
    subgraph VPC["VPC in Selected Region"]
        ALB --> APP["Application: ECS / ACK / SAE"]
        APP --> DB["ApsaraDB RDS: order data"]
    end
    APP --> OSS["Private OSS: images and documents"]
    OSS -. "Events if supported and configured" .-> EB["EventBridge"]
    EB --> FC["Function Compute: image processing"]
    APP -. "Application logs" .-> SLS["Simple Log Service"]
    APP -. "Metrics" .-> MON["CloudMonitor"]
    RAM["RAM / KMS / ActionTrail"] -. "Identity, keys, auditing" .-> APP
~~~

This is a **conceptual diagram**, not a diagram guaranteeing that all connections and triggers work automatically. During implementation, confirm service integration support in the Region, endpoint configuration, permissions, routing, TLS, and data protection for each link. WAF can be an additional layer when the system needs web application protection.

### 5.1. Architectural Decisions and Responsible Parties

| Decision | Related Services | Who Is Primarily Responsible and What Must Be Checked? |
| --- | --- | --- |
| Choose Region and multi-AZ layout | ECS/ACK, RDS, VPC, ALB | Customer selects based on latency, compliance, product availability, and fault-tolerance goals; verify actual multi-AZ config |
| Allow Internet calls to API | ALB, WAF, security groups | Customer opens only necessary ports, configures HTTPS, and filters access |
| Place DB in a private network | VPC, RDS | Customer restricts connection sources only to appropriate applications; avoid arbitrary public exposure |
| Store sensitive images and documents | OSS, RAM, KMS | Customer classifies data, chooses private/public, restricts permissions, and encrypts |
| Process asynchronous tasks | EventBridge, FC | Customer defines triggers, idempotency, error handling, retries, and function permissions |
| Recover from failures | RDS backup, OSS versioning/backup, ECS snapshot | Customer sets RPO/RTO, conducts drills, and records results; feature availability depends on service/tier |
| Detect incidents | CloudMonitor, SLS, ActionTrail | Customer configures thresholds, log retention locations, alert recipients, and response procedures |
| Control budget | Expenses and Costs, tags | Customer tags by project, sets budgets, and reviews spending variances |

## 6. Minimum Controls for a New Environment

Apply in order from account to operations to avoid major rework once the system holds real data.

### Step 1 – Protect the Account and Organize Permissions

- Enable MFA for administrative accounts and appropriate RAM users; do not share root/main account login credentials.
- Use RAM users/roles for specific duties; for applications, prefer roles and temporary credentials rather than storing long-lived AccessKeys in code.
- Separate read, deployment, and administrative permissions; apply the **least privilege** principle.
- Use Resource Groups/tags to group resources by application and environment.

Example of an illustrative RAM policy granting **read-only access to objects within a single OSS prefix**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:learning-private-assets/reports/*"]
    }
  ]
}
~~~

Replace the bucket name and prefix with actual resources, attach the policy to the right RAM role/user, and test using that identity. This policy only allows the `GetObject` action on the declared scope; it **does not** automatically grant bucket listing permissions, make the bucket public, or override other applicable restriction policies.

### Step 2 – Design Networking Along Traffic Flows

- Create a VPC and vSwitches within the appropriate Region/AZ scope.
- Expose only necessary endpoints through a load-balancing layer/protected entry point.
- Keep DBs, management nodes, and internal services on private access scopes whenever possible.
- Configure security groups/ACLs/routing according to a source → destination → protocol/port matrix.
- Test from outside: valid requests must reach the API; direct access to the DB and management ports must be blocked.

### Step 3 – Choose a Reasonable Compute Platform

- Use ECS if OS control is needed; prepare patching, standard images, backups, and process management.
- Use ACK when there is a genuine Kubernetes need; define ownership of the control plane and node pools.
- Use SAE/FC when they fit deployment and load characteristics; check execution duration, concurrency, triggers, network connectivity, and quotas.
- Measure performance and cost rather than picking a technology solely based on popularity.

### Step 4 – Protect Data

- OSS: private by default, verify Block Public Access, RAM/bucket policies, encryption, and lifecycle.
- RDS: network restrictions, dedicated DB accounts, appropriate backups, and restore testing.
- Encryption in transit (e.g., TLS) and at rest; manage keys, key usage permissions, and secret lifecycles.
- Establish data classification, retention, and deletion policies aligned with business needs.

### Step 5 – Build Observability and Auditing

- CloudMonitor: track critical metrics and configure alerts with designated recipients.
- SLS: centralize required application and infrastructure logs, set retention periods, and protect sensitive logs.
- ActionTrail: trace administrative operations via console/API; for long-term storage, configure trails to an appropriate destination.
- Cloud Config: review resource configurations and detect non-compliant changes.

Distinguish **metrics** (values measured over time), **logs** (activity details), and **audit events** (who performed what administrative action). They complement each other.

### Step 6 – Set Budgets and Measure Actual Costs

- Apply tags such as **project=store**, **env=dev**, or **owner=team-a** to allocate costs.
- Enable cost allocation tags when cost analysis by tag is needed.
- Create monthly/quarterly budgets and alert thresholds; review idle ECS instances, disks/snapshots, OSS capacity, Internet traffic, requests, and logs.
- Remember that **budget alerts do not automatically shut down resources or guarantee you won't exceed the budget**; operational follow-up is required after an alert.

## 7. Design and Responsibility Review Exercise

**Scenario:** A three-person team is building a product image upload service. Requirements: API exposed only over HTTPS, original images stored privately, thumbnail generation triggered when a new image arrives, metadata stored in a database, ability to recover data after accidental operations, and cost alerts.

### Task A – Propose an Architecture

Create a diagram or mapping table for at least six components:

1. RAM/roles for deployers and the application.
2. VPC/vSwitches and HTTPS entry point.
3. Service running the API: ECS, ACK, or SAE; justify the choice.
4. Private OSS for original images, scoped read/write permissions per application.
5. RDS to store metadata and backup/recovery policy.
6. EventBridge/FC for event processing, SLS/CloudMonitor/ActionTrail, and cost-viewing tools.

If a selected service is unavailable in the target Region, propose an alternative and explain its limitations.

### Task B – Complete the Responsibility Table

Fill each row below with **Alibaba Cloud**, **customer**, or **both by layer**, along with expected verification:

| Item to Control | Primary Party | Expected Verification |
| --- | --- | --- |
| Protecting physical servers running ECS | Alibaba Cloud | Cross-check responsibility model and product scope documentation |
| Patching ECS guest OS | Customer | Patches applied, with configuration/vulnerability scan evidence |
| Preventing anonymous access to the OSS bucket storing original images | Customer | Block Public Access/policies correct; anonymous GET attempt is denied |
| Protecting the ACK managed control plane | Alibaba Cloud | Identify exact cluster type and boundary in ACK documentation |
| Checking container images and Kubernetes RBAC | Customer | Image scanning, review of service account permissions and network policies |
| Managing FC execution platform and image-processing code | Both by layer | Service operates the runtime environment; customer checks code, role, and triggers |
| Setting backup retention and testing RDS restore | Customer | Restore test results recorded, RPO/RTO measured |
| Creating alerts for API errors or cost spikes | Customer | Trigger a test error or use a test threshold; confirm recipients see the alert |

### Task C – Analyze Two Incidents

**Incident 1:** Personal image files in OSS are readable without logging in. Trace ACLs, bucket policies, Block Public Access, roles, and access logs. Propose how to lock down access, assess impact scope, and verify that anonymous access is blocked.

**Incident 2:** The system is running fine, yet month-end costs spike because test ECS instances were left running and logs were retained too long. Identify cost-generating resources, assign owners/tags, set budgets, and establish a test-environment cleanup process.

### Completion Criteria

- Chosen services directly address the requirements; every decision has a rationale.
- The responsibility table clearly specifies **which layer** is managed by the provider and **which layer** by the customer.
- Actual verification is performed for network access, OSS permissions, restore, and alerting.
- Includes RPO/RTO descriptions, Region/AZ choices, cost estimates, and a misconfiguration response plan.

## 8. Common Mistakes

| Misconception | Correct Understanding |
| --- | --- |
| “Once in the cloud, the provider secures everything.” | Alibaba Cloud secures infrastructure and managed components; customers still manage identity, configuration, data, and applications. |
| “Using RDS means no need to think about backups.” | You must define recovery targets, retention policies, service limits, and rehearse restores. |
| “OSS storage is durable, so data cannot be lost.” | Durable storage does not prevent accidental deletion, overwrites, permission leaks, or logic bugs; configure versioning/backups and proper permissions. |
| “ACK managed automatically patches all containers and nodes.” | Must distinguish control plane, node pool type, and container images; customers still manage workloads. |
| “Function Compute doesn't need permissions.” | Functions must have a role with least-privilege permissions for each service called. |
| “Having CloudMonitor guarantees you'll receive alerts.” | You must configure rules, notification channels, and verify alerts actually fire. |
| “Setting a budget stops the system automatically at the threshold.” | Budgets primarily track and alert; cost-handling workflows and operational policies are still required. |
| “CORS already restricts access to OSS.” | CORS only controls cross-origin browser access, not authentication or bucket/RAM policies. |

## 9. Self-Check Questions

**1. An API running on ECS is exploited via an old library; who updates the library?** The application team/customer, because it is a dependency of their code and the environment they deployed.

**2. Why do RDS or FC reduce operational burden without eliminating customer responsibility?** Because data, business logic, access permissions, and service usage configurations still belong to the customer.

**3. To allow FC to read images only in one OSS folder, what must be considered?** Assign a RAM role to the function, grant only necessary actions on the exact bucket/prefix, check bucket policies/Block Public Access, and test both allowed and denied access.

**4. What data type is needed to determine who modified a security group?** Audit events from ActionTrail, supplemented by relevant logs and configuration history for investigation.

**5. Why must a system running across multiple AZs still test data recovery?** Because infrastructure distribution and data recovery are distinct goals; human error, application bugs, or logical data loss can still occur.

## 10. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **IaaS** | Infrastructure service where users administer more software layers |
| **Managed service** | A service where the provider operates additional platform components within a published scope |
| **Serverless / FaaS** | A model for running apps/functions with more infrastructure managed by the provider |
| **RAM** | Resource Access Management: manages identities and resource access permissions |
| **VPC / vSwitch** | Virtual private network and network segments within a VPC |
| **ACL / policy / security group** | Access restriction mechanisms at different layers; each mechanism's scope must be understood |
| **RPO** | Maximum acceptable data loss upon recovery |
| **RTO** | Maximum acceptable time to restore service |
| **Least privilege** | Granting only necessary permissions within the required scope and duration |
| **Shared responsibility** | Delineating security/operational duties between provider and customer by layer |

## Official Reference Documentation

The links below are used to verify per-service responsibilities and check for updates as products evolve:

1. [Alibaba Cloud Well-Architected Framework – Shared Responsibility Model](https://www.alibabacloud.com/help/en/well-architected/overview-3).
2. [ECS – Shared security responsibility model](https://www.alibabacloud.com/help/en/ecs/user-guide/ecs-shared-responsibility-model).
3. [ACK – Shared responsibility model](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/shared-responsibility-model).
4. [OSS – Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) and [OSS Permissions and Access Control Overview](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview).
5. [Function Compute – What is Function Compute](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute) and [Grant Function Compute permissions to access other Alibaba Cloud services](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services).
6. [RAM – Manage RAM user permissions](https://www.alibabacloud.com/help/en/ram/user-guide/grant-permissions-to-the-ram-user).
7. [ECS – Monitoring and logging](https://www.alibabacloud.com/help/en/ecs/user-guide/monitoring-and-logging).
8. [Expenses and Costs – Budget management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget).

**Remember:** When designing on Alibaba Cloud, ask three questions simultaneously: **“Which service solves the requirement?”**, **“Who is responsible for configuring and protecting each layer?”**, and **“How do we verify the system operates securely, recovers reliably, and has controllable costs?”**
