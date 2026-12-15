# New cloud resource review

## Lesson objectives

Every new cloud resource can introduce an additional entry point, identity, data flow, or connection path to existing systems. A publicly exposed storage bucket, an Internet-facing database, an overly broad service account, or a new management port can increase the attack surface the moment it is created.

After this lesson, learners can:

- Identify when and from which sources requests to create new cloud resources originate.
- Gather the information needed to evaluate assets, data, identities, networks, and observability.
- Perform pre-deployment reviews and post-deployment verification.
- Detect configurations that expand the attack surface, handle exceptions, and track configuration changes across the resource lifecycle.

## 1. Why review new cloud resources?

Cloud platforms allow creating VMs, networks, databases, storage repositories, serverless functions, queues, container clusters, and managed services via a single configuration change or API call. This speed enables development teams to deploy rapidly, but it also allows resources to appear before security teams are aware.

A new resource is not merely an object in a cloud account. It can:

- Open new access points from the Internet or internal networks.
- Create machine identities, roles, keys, or tokens authorized to invoke other services.
- Store sensitive data or receive data from other systems.
- Create connections across network zones, accounts, projects, or environments.
- Spawn management endpoints, APIs, network ports, and shared services.
- Generate additional logs, copies, snapshots, or backups requiring protection.

New cloud resource review is a controlled inspection before and after resource creation to confirm purpose, owner, access scope, security configuration, and monitoring. The goal is to catch dangerous configurations early while modification costs are low, while keeping asset inventories and attack surface maps accurate.

Reviews must apply to resources created via Infrastructure as Code (IaC), CI/CD pipelines, APIs, management consoles, and manual actions. Monitoring only pipelines risks missing resources created directly in the console.

## 2. Identifying which resources require review

A creation event can originate from multiple sources: change requests, IaC pull requests, deployment pipelines, cloud provider audit events, configuration management systems, or findings from inventory tools. Combine pre-deployment declarative sources with post-deployment live event sources.

Common resource groups requiring review include:

| Resource group | Examples | Attack surface focus |
|---|---|---|
| Compute | VMs, node pools, container services, serverless functions | OS and runtime, open ports, workload permissions, metadata service, Internet reachability |
| Network | VPC/VNet, subnets, routes, firewall rules, load balancers, public IPs | Ingress and egress paths, segmentation, cross-environment routing, management ports, public addresses |
| Storage | Object storage, file shares, volumes, snapshots, backups | Public permissions, sharing permissions, encryption, retention, cross-account access, sensitive data |
| Data | Databases, data warehouses, caches, search services | Endpoints, authentication, read/write permissions, encryption, backups, workload and admin access |
| Identity | Users, groups, roles, service accounts, workload identities, access keys | Overly broad permissions, trust policies, role impersonation, long-lived credentials, privilege escalation |
| Integration & orchestration | Queues, topics, event buses, API gateways, workflows | Who can send or receive messages, service-to-service auth, payload data, endpoints, trigger permissions |
| Security & governance | KMS keys, secret stores, logging workspaces, security services | Key usage permissions, secret read access, log scope, ability to alter or delete evidence |

Not every change carries the same risk. Creating a dedicated subnet for a test environment may warrant a different review depth than creating a customer database open to the Internet. Nevertheless, every new resource must be identified, assigned an owner, and recorded in the asset inventory.

## 3. Gathering context before assessment

A resource cannot be evaluated solely from its name or service type. Reviewers must understand the resource's role in the architecture and the data it handles. Request records should contain:

| Information | Questions to answer |
|---|---|
| Identification & location | Which organization, cloud account, subscription, or project is the resource in? Which region and environment? |
| Purpose | Which service, process, or workload does the resource serve? Why is creation needed? |
| Ownership | Which team holds technical, operational, and incident-response accountability? Who is the business approver? |
| Data classification | Does the resource store, process, or transmit public, internal, sensitive, or regulated data? |
| Connectivity | Which sources connect to the resource? Which targets must it call? Is there Internet access? |
| Identity | Which workloads or users need access? What is least privilege? How are credentials issued and rotated? |
| Lifecycle | When is the resource created, modified, re-reviewed, and retired? Does it autoscale or replicate? |

Without an owner, purpose, or data classification, reviewers cannot fully assess impact. Missing details must be supplied before placing the resource in environments with critical data or connections. Temporary test resources still require an owner and a deletion deadline.

## 4. Areas to inspect

### 4.1. Identity and access permissions

Inspect human identities and workload identities. Determine who can create, read, modify, delete, or share the resource; which roles attach to workloads; whom trust policies allow to assume roles; and which permissions allow creating new identities or granting new permissions.

Prioritize least privilege by action and resource. Avoid attaching account-wide admin roles to workloads that only need to read one storage area. Never embed long-lived access keys in images, source code, or unprotected environment variables. For workload identities, verify binding constraints by service account, namespace, project, or audience so other workloads cannot abuse the identity.

### 4.2. Network and reachability

Determine whether the resource has a public IP, public endpoint, or Internet-facing load balancer. Check firewall rules, security groups, network ACLs, route tables, peering, private endpoints, and VPN connections. For management ports, allow only identified management sources with appropriate authentication.

Check both ingress and egress. A workload without a public IP can still reach sensitive services via internal routes or exfiltrate data via broad egress. Evaluate flows between production and development, across accounts, and across regions. Do not rely on a "private subnet" label as sole proof that a resource is unreachable.

### 4.3. Data and storage

Identify data written to the resource, data sources, consumers, and retention periods. Check public access permissions, cross-account sharing, encryption in transit and at rest, key management, snapshots, backups, and data replicas.

For object storage, inspect public access blocks, bucket policies, access points, effective ACLs, and permissions from other identities. For databases, check endpoints, authentication mechanisms, schema or table permissions, encryption, backups, and recoverability. For logs or queues, check whether sensitive data may appear in message contents or log fields.

### 4.4. Baseline configuration and deployment chain

Check images, runtime versions, encryption configurations, debug modes, default ports, admin accounts, update policies, and extensions. For containers or serverless, check execution permissions, dependent packages, configuration variables, and referenced secrets.

Compare IaC changes against organizational baselines and policy-as-code. Identify which configurations come from shared modules, which are overridden, and who can modify them post-deployment. Even an approved module can produce an insecure configuration if input parameters allow overly broad permissions.

### 4.5. Logging, monitoring, and response readiness

Confirm required management and access events are logged, logs flow to a central location, and permissions to delete or alter logs are restricted. Verify alerts for events such as opening public permissions, modifying firewalls, granting privileged roles, disabling encryption, or stopping log collection.

Ensure operations teams know the new resource exists and have incident-handling instructions. Critical resources require an on-call owner, backup and recovery procedures, and isolation steps when intrusion is detected.

## 5. Pre- and post-deployment review process

A practical workflow may consist of these steps:

1. **Receive request or creation event.** Collect IaC changes, request metadata, initiator, cloud account, resource type, and target timestamp.
2. **Reconcile architecture and asset catalog.** Identify related services, data, environments, owners, and new dependencies.
3. **Assess attack surface.** Inspect identities, networks, data, baseline configs, admin permissions, and connection flows.
4. **Apply automated controls.** Run IaC checks, policy-as-code, secret scanning, and baseline rules. Route critical findings to accountable owners.
5. **Make deployment decision.** Permit when mandatory conditions pass; require config fixes on errors; or process exceptions with owner, scope, and expiry.
6. **Verify actual state.** After creation, read configuration from the cloud control plane and compare with the approved change. Confirm no unexpected differences.
7. **Record and monitor.** Update inventory, data flow diagrams, owners, alerts, and review schedules. Monitor drift across the lifecycle.

The decision flow can be represented as follows:

```mermaid
flowchart TD
    A[Receive resource creation request or event] --> B[Collect metadata and configuration changes]
    B --> C[Evaluate assets, data, identity, and network]
    C --> D{Meets baseline and policies?}
    D -->|Yes| E[Permit deployment]
    D -->|No| F[Fix configuration or file exception]
    F --> G{Exception approved?}
    G -->|No| H[Pause or reject deployment]
    G -->|Yes| E
    E --> I[Verify actual configuration]
    I --> J[Update inventory and monitor drift]
```

Pre-deployment review blocks errors before resource creation. Post-deployment review confirms actual state, since configurations may differ due to runtime parameters, inherited permissions, service defaults, or out-of-pipeline changes.

## 6. Risk-based prioritization

When request volume is high, prioritize by the resource's potential to create attack paths and system impact. Consider:

- **Exposure level:** public endpoints, public IPs, connections from untrusted networks, or cross-account sharing.
- **Data sensitivity:** customer data, authentication credentials, financial data, or specially regulated data.
- **Identity privileges:** admin roles, role-creation rights, secret-read rights, policy-edit rights, or multi-account access.
- **Service criticality:** impact on authentication, payments, core data storage, or production operations.
- **Observability:** presence of logs, alerts, and an on-call owner.
- **Lateral spread potential:** whether the resource can connect to multiple workloads, network zones, or other environments.

For example, a bucket storing public data in a test environment may be low risk if properly configured. A bucket holding copies of customer data with a policy permitting any principal to read requires immediate handling. Priority must be based on actual configuration and context, not merely service name.

## 7. Practical example: creating a new database

A product team requests a new managed database to store order information. The database resides in production and is accessed by backend applications. The requester proposes enabling a public endpoint for convenience when testing from personal machines.

The reviewer determines that order data contains customer information and the database only needs access from backends within the application network. The design is adjusted as follows:

1. Place the database in a private subnet and disable the public endpoint.
2. Security group permits connections only from the backend security group on the required database port.
3. Application uses a dedicated workload identity with minimal database permissions; no admin account for routine queries.
4. Enable encryption at rest and in transit; encryption keys controlled by KMS with restricted usage permissions.
5. Enable appropriate audit logs, forward logs to central logging, and alert on access configuration changes.
6. Configure backups, retention period, and restore testing per service requirements.

After deployment, the review team reads back the database configuration, security group, and identity from the control plane. They verify permitted backend connectivity, test rejected connections from an unauthorized source, confirm the public endpoint is inactive, and verify logs arrive centrally. Results are linked to the change request and asset record.

If the product team still needs testing access, they can use a VPN or a dedicated development environment with appropriate data. Exposing a production database to the Internet is not an acceptable default for convenience.

## 8. Handling exceptions and non-compliant configurations

Not every request can immediately meet the baseline. A legacy service may need a special port or a partner integration may require connections from a specific IP range. In such cases, the exception record must state:

- Specific resource, account, environment, and configuration granted the exception.
- Business and technical reasons why the baseline requirement cannot yet be met.
- Potential attack paths or impacts.
- Additional mitigations, scope, and testing methods.
- Resource owner, risk approver, and expiration date.
- Exception closure conditions and plan to return to baseline.

Exceptions must be scoped by resource, port, source, destination, and time. Avoid broad account- or project-wide exceptions when only one workload needs special access. Upon expiration, the system must remind the responsible owner to review, renew with approval, or automatically revoke if policy allows.

If a configuration introduces severe risk—such as a publicly accessible database containing sensitive data—pause deployment or isolate the resource until remediated. Decisions to proceed must be made by an authorized risk acceptor per organizational policy.

## 9. Tracking drift and resource lifecycle

Review at creation time is only the starting point. Configurations can change as operations teams add rules, scale workloads, change roles, enable integrations, restore backups, or migrate regions. This is **configuration drift**: actual state differing from approved state or expected baseline.

To detect drift:

- Store expected configurations in version-controlled IaC or configuration management systems.
- Collect change events from cloud audit logs and correlate them to initiating users or workloads.
- Periodically reconcile actual state against baselines, policies, and inventories.
- Alert on changes that expand permissions, expose endpoints publicly, disable encryption, or drop logs.
- Assign drift findings to owners with remediation deadlines; re-verify after fixes.

When a resource is no longer needed, revoke associated permissions and credentials, delete or archive data per policy, handle snapshots and backups, remove DNS or routes, release public IPs, and update inventory. A stopped workload with lingering endpoints, keys, or data copies can continue to pose risk.

## 10. Illustrative review record

The template below shows fields that should be retained. Field names and statuses should be adapted to the organization's change management system.

```yaml
change_id: CHG-2026-0318
resource_id: orders-db-prod
resource_type: managed_database
cloud_scope:
  account: production-account
  region: ap-southeast-1
  environment: production
purpose: "Store order data"
data_classification: "Confidential"
owner: "Orders platform team"
review:
  identity: "Dedicated workload identity, database-scoped permissions"
  network: "Private endpoint; only backend security group permitted"
  data_protection: "Encryption at rest and in transit; backups enabled"
  logging: "Audit logs forwarded to central logging workspace"
  validation: "Tested permitted connection and rejected connection"
decision: "Approved"
reviewer: "Cloud security"
evidence:
  - "iac-review-0318"
  - "runtime-config-check-0318"
  - "connectivity-test-0318"
next_review: "2027-02-28"
```

Do not include passwords, tokens, private keys, or customer data in records. Use resource identifiers and links to an access-controlled evidence system. Retain approved configuration versions or change code so decisions can be reconstructed during incident investigations.

## 11. Review checklist

Before allowing a new resource into operation, confirm:

- [ ] A creation request or event is recorded and traceable to an initiator.
- [ ] The resource has an identifier, purpose, cloud scope, environment, and owner.
- [ ] Data is classified; sources, destinations, and data flows are identified.
- [ ] User and workload identities follow least privilege; trust policies and credentials are checked.
- [ ] Public endpoints, public IPs, firewall rules, routes, and egress are reviewed.
- [ ] Data access permissions, encryption, keys, snapshots, and backups are appropriate.
- [ ] Images, runtimes, secrets, baseline configs, and IaC changes meet the baseline.
- [ ] Audit logs, alerts, and response procedures are active.
- [ ] Post-deployment checks confirm actual state matches approved configuration.
- [ ] Exceptions have scope, mitigations, approver, and expiration date.
- [ ] Inventory, connectivity diagrams, and review schedules are updated.
- [ ] Drift detection and end-of-life resource revocation processes are in place.

## 12. Conclusion

New cloud resource review helps organizations control entry points, identities, data flows, and connections created when infrastructure changes. An effective process combines pre-deployment checks, post-deployment verification of actual configurations, and lifecycle drift monitoring. Every resource must have a purpose, owner, access scope, protective controls, and verification evidence so the attack surface remains identified and managed.
