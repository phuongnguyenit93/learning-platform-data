# Self-Managed, Operators, and Managed Kafka Services

When bringing Apache Kafka into production, teams must choose a deployment model and decide how operational responsibilities are shared. Three models are common:

- **Self-managed:** the team provisions bare-metal servers/VMs or Kubernetes, installs Kafka, and manages KRaft, storage, networking, security, upgrades, scaling, monitoring, and recovery.
- **Kubernetes operator:** the team declares desired state via Custom Resources (CRs); the operator watches and reconciles Kubernetes resources alongside Kafka components supported by the product.
- **Managed Kafka service:** a cloud provider or streaming platform vendor operates most or all broker infrastructure and the control plane; the team focuses on topics, clients, data, access control, and application integration.

No single model fits every organization. The choice depends on SRE/Kafka expertise, control requirements, deployment environment, compliance, availability targets, cost, and how much the required Kafka capabilities diverge from what a platform offers.

In the KAFKA module, learners need to understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft to evaluate each model. Regardless of the option chosen, operational quality still depends on partition design, replication factor, `min.insync.replicas`, producer `acks`, consumer behavior, data contracts, security, and recovery planning.

## 1. Three Deployment Models

### 1.1. Self-managed Kafka

With self-managed deployments, the team controls the entire stack. Kafka can run on bare metal, VMs, or Kubernetes without a specialized operator.

The team is responsible for:
- Selecting hardware, CPU, RAM, disks, and networking.
- Installing Kafka, configuring KRaft roles and the metadata quorum.
- Provisioning brokers, listeners, advertised listeners, and storage.
- Configuring TLS, SASL, ACLs, quotas, and auditing.
- Designing replication, rack awareness, and partition placement.
- Monitoring brokers, controllers, ISR, request latency, disks, GC, and consumer lag.
- Upgrading Kafka/JDK, running rolling restarts, and modifying configs.
- Scaling brokers, reassigning partitions, and load balancing.
- Backing up configs, replicating to DR clusters, and testing failover.
- Incident response, capacity planning, and on-call rotation.

Self-managed fits organizations needing deep control, specialized hardware/networking, custom broker tuning, or possessing experienced Kafka operations teams.

Direct infrastructure cost can be lower when leveraging existing hardware and staff. However, you must factor in engineering effort, 24/7 on-call, upgrades, security, monitoring, DR, disk replacements, and incident time.

### 1.2. Kubernetes operator

A Kubernetes operator is an application that manages a cluster through the Kubernetes API. Operators typically ship Custom Resource Definitions (CRDs) allowing users to declaratively describe Kafka clusters, node pools, topics, users, or connectors.

Examples:
- **Strimzi:** open-source operator for Apache Kafka on Kubernetes; provides resources managing Kafka, Kafka Connect, topics, users, MirrorMaker 2, and related components depending on version.
- **Confluent for Kubernetes (CFK):** operator for Confluent Platform managing Kafka, KRaft controllers, and Confluent components via custom resources.

An operator is not an external managed service outside Kubernetes. The team still operates the Kubernetes cluster, nodes, CNI, CSI, storage classes, ingress/load balancers, secrets, RBAC, network policies, and the operator itself.

Operators automate many Day-1 and Day-2 tasks:
- Provisioning stateful workloads, Services, ConfigMaps, Secrets, and PersistentVolumeClaims.
- Continuously comparing actual state against declared state.
- Performing rolling updates when configs or images change.
- Creating listeners, certificates, or user/topic resources per operator capabilities.
- Managing node pools and supporting scaling workflows per product capabilities.
- Surfacing status/conditions so operators can observe reconciliation progress.

Operators reduce manual toil and standardize workflows, but they do not replace Kafka knowledge. A misconfigured CR can trigger unintended restarts or cluster changes; operators can also fail, lack RBAC permissions, lose API connectivity, or lack support for an action in the running version.

### 1.3. Managed Kafka service

A managed service delivers Kafka clusters via a cloud provider or streaming platform vendor. Users create clusters, choose regions/cluster types, and configure client access via console, API, or IaC.

Market examples:
- **Amazon MSK:** managed Kafka service with deployment types and features depending on MSK Provisioned or Serverless choices.
- **Confluent Cloud:** managed streaming service with a Kafka-compatible engine and integrated streaming components depending on tier/cluster type.
- Other managed Kafka providers offer varying levels of control, compatibility, and SLAs.

The provider typically manages core infrastructure tasks such as provisioning brokers, replacing failed machines, OS patching, running the control plane, and handling certain upgrades/scaling operations. Exact scope varies by product, tier, region, and contract.

Consuming teams remain responsible for:
- Designing topics, partitions, retention, and replication policies within service limits.
- Managing schemas, data contracts, producers/consumers, and application retries.
- Granting client access, authentication, and authorization per provider model.
- Monitoring consumer lag, throughput, quotas, request errors, and costs.
- Managing connectors, stream processing, and downstream integrations.
- Designing DR, cross-region replication, and testing application failover.
- Understanding API limits, version compatibility, feature availability, and SLAs.

Managed services reduce broker operations toil, yet do not eliminate responsibility for data, applications, client security, quotas, and disaster recovery.

## 2. How Does an Operator Work?

An operator implements a control loop. Users declare desired state in a custom resource. The operator reads desired state, observes actual Kubernetes/Kafka state, computes differences, and acts to converge the system toward desired state.

~~~mermaid
flowchart TD
    U[Platform engineer updates Kafka CR] --> API[Kubernetes API server]
    API --> STORE[CRD object: desired state]
    STORE --> OP[Kafka Operator]
    OP --> OBS[Read actual state: Pods, PVCs, Services, Kafka status]
    OBS --> DIFF[Compare desired vs actual state]
    DIFF --> ACT[Reconcile: create, update, restart, scale]
    ACT --> K8S[Kubernetes resources]
    K8S --> BROKERS[Kafka brokers and KRaft controllers]
    BROKERS --> STATUS[Update status / conditions]
    STATUS --> OP
    STATUS --> U
~~~

### 2.1. Desired state and actual state

For instance, an operator wants a cluster with three brokers, a TLS listener, persistent storage, and appropriate replication factor. They update the CR rather than creating individual StatefulSets, Services, and Secrets manually.

The operator reads the CR and creates/updates the corresponding resources. If a Pod is accidentally deleted, Kubernetes controllers and the operator recreate the workload per the declared config.

Distinguish:
- **Desired state:** configuration in CRs, Helm values, or manifests.
- **Actual state:** currently running Pods, PVCs, Services, Kafka processes, and cluster state.
- **Status/conditions:** reconciliation state, errors, or unmet conditions.

`kubectl apply` succeeding only confirms the API server accepted the manifest. It does not prove brokers are ready, partitions are balanced, or producers/consumers are working.

### 2.2. Reconciliation is a continuous loop

Operators typically reconcile when:
- A CR is created or updated.
- A watched resource changes.
- A restart or error event occurs.
- A periodic reconciliation interval fires.
- A previous operation was incomplete and needs continuation.

A small edit in a CR can trigger a rolling restart if it affects the Pod template or restart-required configs. Consult operator/version docs to see which fields update dynamically and which require restarts.

Never manually edit resources owned by an operator without explicit instructions. The operator may overwrite manual changes on its next reconciliation loop.

### 2.3. Operators do not automate every Kafka operation

An operator can spin up brokers and handle Pod lifecycles, yet many decisions remain with operators:
- Choosing replication factor and `min.insync.replicas`.
- Deciding when to add or remove brokers.
- Controlling partition reassignment speeds.
- Assessing ISR and capacity before rolling updates.
- Designing retention, compaction, and quotas.
- Setting ACL policies, schema compatibility, and data ownership.
- Planning DR and defining RPO/RTO.
- Investigating consumer lag or application bugs.

Some operators integrate Cruise Control or partition-balancing tools, but these must be enabled and configured properly. Never assume every operator automatically moves data or rebalances partitions simply because broker count increased.

## 3. Comparing Operational Responsibilities

The table below shows general patterns. Always verify actual scope against the specific operator or managed service.

| Task | Self-managed | Kubernetes operator | Managed service |
|---|---|---|---|
| Hardware/VMs | Team | Team/Kubernetes platform | Provider |
| Kubernetes cluster | Team if using K8s | Team | Usually hidden from customers |
| Installing Kafka brokers | Team | Assisted by operator | Provider |
| KRaft controller lifecycle | Team | Assisted by operator per version | Provider |
| OS patching | Team | Team manages nodes; operator manages workloads | Provider |
| Kafka upgrades | Team | Team chooses version; operator executes workflow | Provider or per maintenance policy |
| Disks/PVCs | Team | Team + CSI/operator | Provider |
| Topics/partitions | Team | Declarable via Topic Operator/API | User via API/console within service limits |
| Clients/schemas | Team | Team | Team |
| ACLs/identities | Team | Team; operator may assist users/certs | User via service IAM/ACLs |
| Broker monitoring | Team | Team; operator provides status/metrics integration | Provider metrics + user monitors workloads |
| Consumer lag | Team | Team | Team |
| Capacity planning | Team | Team | Shared with provider |
| Backup/DR | Team | Team | Shared; depends on service |
| Application incidents | Team | Team | Team |
| Broker infrastructure incidents | Team | Team and operator/Kubernetes | Provider |

### 3.1. Shared responsibility

A common mistake is assuming a managed service or operator owns the entire event streaming system.

Examples:
- A provider may replace a failed broker, yet consumers can still process slowly and build lag.
- An operator may recreate a Pod, yet the PVC may fail to mount due to CSI or storage backend issues.
- A provider may guarantee control plane SLA, yet applications can still lose events due to misconfigured producers/consumers.
- An operator may create a `KafkaUser`, yet granted ACLs can be overly permissive if manifests are poorly designed.
- A managed service may replicate across multiple AZs, yet that does not automatically provide cross-region DR.

Establish an ownership matrix and escalation path across application teams, platform teams, security, cloud providers, and vendor support.

## 4. When to Choose Self-Managed

Self-managed is typically suitable when one or more conditions apply:

- Deep control over broker configs, OS, storage, networking, or rack placement is needed.
- On-premises hardware or private datacenter deployment is required.
- Data or network regulations disallow external cloud services.
- Workloads are large and steady, allowing the organization to optimize infrastructure costs.
- An experienced Kafka/SRE team already operates clusters, on-call, and DR.
- Experimental or custom components unsupported by managed services are required.
- Full control over upgrade schedules, maintenance, and broker lifecycles is desired.

Self-managed is unsuitable for critical clusters lacking dedicated on-call staff, upgrade workflows, ISR/disk monitoring, or tested recovery procedures. A self-hosted cluster may run fine in demos yet become an operational liability as load and tenant counts grow.

### 4.1. Commonly overlooked costs

Do not count VM and disk prices alone. Total cost also includes:
- Platform/SRE engineering time and on-call rotations.
- Monitoring, logging, tracing, and alerting infrastructure.
- Backups, DR replication, and standby storage.
- Network load balancers, cross-AZ traffic, and data transfer.
- Patching, vulnerability management, and certificate rotation.
- Upgrade testing, capacity testing, and chaos/failure testing.
- Cost of incidents, downtime, and lost opportunity.

Ignoring these factors makes self-managed appear artificially cheaper than reality.

## 5. When to Choose a Kubernetes Operator

An operator fits organizations standardized on Kubernetes that want Kafka offered as a platform service managed via GitOps or declarative workflows.

Recommended prerequisites:
- Production Kubernetes platform with stable node pools, CNI, CSI, and RBAC.
- Persistent storage offering Kafka-grade performance and durability.
- Team fluent in StatefulSets, PodDisruptionBudgets, scheduling, and network policies.
- Process for managing CRD/operator versions.
- Tested rolling update and storage recovery procedures.
- Engineers owning Kafka semantics alongside the Kubernetes platform.

### 5.1. Benefits

- Cluster configurations version-controlled in Git.
- Consistent reproduction across dev/staging/prod environments.
- Automated Kubernetes resource creation and lifecycle support.
- Declarative topic/user management if supported by the operator.
- Native integration with Kubernetes secrets, certificates, and RBAC.
- Standardized provisioning and change review workflows.

### 5.2. Risks and limitations

- Kafka depends on the health of the Kubernetes control plane, nodes, and storage.
- Pod restarts or rescheduling do not guarantee brokers have recovered data and ISR.
- PVCs and storage classes can constrain mobility or resizing.
- Operator/CRD upgrades follow separate compatibility matrices.
- Misconfigured CRs or uncontrolled rollouts can restart many brokers.
- Debugging requires simultaneous mastery of Kafka, Kubernetes, CNI, CSI, and the operator.
- Certain changes require ordered restarts or migrations.

### 5.3. Designing Kubernetes for Kafka

Areas to verify:

**Node placement**
- Use anti-affinity or topology spread to avoid co-locating brokers on the same node/rack when fault isolation is required.
- Separate brokers and KRaft controllers if topology and load demand it.
- Avoid concentrating brokers of the same replica set in one availability zone.
- Ensure nodes maintain CPU/RAM and network headroom.

**Storage**
- Use persistent volumes with predictable latency/throughput.
- Verify reclaim policies, volume expansion, and snapshot behavior.
- Never use ephemeral container filesystems for production logs.
- Evaluate IOPS, throughput, burst limits, and network storage latency.
- Test Pod rescheduling and volume reattachment.

**Disruption**
- Configure appropriate PodDisruptionBudgets.
- Avoid draining multiple nodes holding replicas of the same partition simultaneously.
- Perform node maintenance incrementally while watching ISR.
- Ensure rolling restarts preserve controller quorum majority.

**Network**
- Confirm advertised listeners are reachable from external clients.
- Configure load balancers/bootstrap and per-broker endpoints appropriately.
- Ensure `NetworkPolicy` permits required broker, controller, metrics, operator, and client traffic.
- Check DNS, TLS SANs, and cross-zone traffic paths.

## 6. When to Choose a Managed Kafka Service

A managed service fits organizations wanting to offload broker operations and focus engineering on applications, data, and products.

Commonly fitting cases:
- Small teams without dedicated Kafka SRE/on-call.
- Fast time-to-deployment in the cloud.
- Workloads needing elasticity within the service's scaling model.
- Desire for native integration with cloud IAM, VPCs, monitoring, and billing.
- No need for custom broker-level tweaks outside service boundaries.
- Willingness to accept the provider's service limits, version support, and maintenance policies.

### 6.1. Benefits

- No procuring, installing, or replacing broker hosts.
- Provider manages most patching and broker infrastructure.
- Integrates with private networking, IAM, and cloud monitoring.
- Pricing models tied to clusters, capacity, or throughput depending on the service.
- Contractual support and escalation paths.
- Some services bundle Kafka Connect, Schema Registry, replication, or stream processing.

### 6.2. Limitations to evaluate

- Not every Kafka API, config, or feature is exposed identically to self-managed.
- Quotas, partition counts, message sizes, connections, and throughput may have hard limits.
- Certain broker-level operations are disallowed for customers.
- Data transfer, cross-region, and storage costs can grow quickly.
- Regions, cloud providers, and network topologies can introduce lock-in.
- Maintenance, upgrades, and scaling may follow provider schedules/workflows.
- Service SLAs do not replace application or data pipeline SLAs.

### 6.3. Check compatibility thoroughly before choosing

Do not merely ask "does it speak the Kafka protocol?". Verify:
- Kafka protocol/API compatibility and supported versions.
- Recommended producer/consumer client versions.
- Transactions and idempotent producers.
- Compression codecs and message size limits.
- Consumer group behavior and offset management.
- ACL, IAM, OAuth/SASL, and certificate requirements.
- Topic configs, retention, compaction, and quotas.
- Kafka Connect connector availability.
- MirrorMaker 2, Cluster Linking, or equivalent replication mechanisms.
- Metrics, audit logs, schema registry, and governance.
- Data/config export paths if migrating away later.

An application connecting with a Kafka client does not guarantee every operational Kafka feature is supported.

## 7. Overall Comparison

| Criterion | Self-managed | Kubernetes operator | Managed service |
|---|---|---|---|
| Broker control | Highest | High, within operator scope | Lower |
| Broker operational effort | Very high | Medium to high | Lower |
| Kubernetes dependency | Optional | Mandatory | Typically none |
| OS/hardware management | Self | Self at Kubernetes/node layer | Provider |
| Kafka upgrades | Decide and execute | Decide; operator assists execution | Provider or per service workflow |
| Storage management | Self | Self, including CSI/PVC | Provider |
| Broker customization | Broad | Dependent on CRD/operator | Within service limits |
| Time-to-market | Slower without existing platform | Fast when K8s is standardized | Typically fast |
| Direct costs | Infrastructure and staff | K8s + Kafka + staff | Service fees and data transfer |
| Lock-in | Lower with standard Apache Kafka | Adds operator/CRD dependency | Dependent on provider APIs, quotas, and features |
| Best fit | Strong Kafka/SRE team needing control | Mature Kubernetes platform | Teams wanting minimal broker operations |

### 7.1. Simple decision tree

~~~mermaid
flowchart TD
    A[Choose Kafka model] --> B{Have 24/7 Kafka operations team?}
    B -->|No| C{Managed service meets compliance and features?}
    C -->|Yes| M[Managed Kafka]
    C -->|No| D{Have production Kubernetes platform?}
    D -->|Yes| O[Operator + platform SRE]
    D -->|No| E[Invest in platform/SRE or redesign requirements]
    B -->|Yes| F{Need deep broker/OS/storage control?}
    F -->|Yes| S[Self-managed]
    F -->|No| G{Standardized on Kubernetes?}
    G -->|Yes| O
    G -->|No| M
~~~

This is an initial filter. Before finalizing, evaluate workloads, data residency, compatibility, DR, networking, cost, and support contracts.

## 8. Cluster Lifecycle Management

Regardless of deployment model, Kafka lifecycle operations must follow structured processes.

### 8.1. Provisioning

Before creating a cluster:
1. Estimate ingress/egress throughput and peak bursts.
2. Calculate partition counts, replication factors, and retention.
3. Determine broker count, controller quorum, and fault domains.
4. Select storage capacity, IOPS, throughput, and growth headroom.
5. Design listeners, TLS, SASL/IAM, and ACLs.
6. Define topic naming, ownership, quotas, and data contracts.
7. Set up metrics, logs, alerts, and on-call.
8. Define RPO/RTO and DR topology.
9. Pin Kafka, JDK, and client versions for compatibility.
10. Build a staging environment closely mirroring production for testing.

### 8.2. KRaft and the controller quorum

In KRaft, cluster metadata is managed by the controller quorum. When choosing a model:
- Define controller roles and broker roles.
- For production clusters, consider separating controllers and brokers if load/availability warrants it.
- Ensure the controller quorum has proper node counts and failure-domain placement.
- Monitor metadata quorum lag, leader, and controller status.
- Protect metadata log directories and controller replacement procedures.
- Never treat restarting a broker as equivalent to restarting a controller.

Operators may manage controller lifecycles by version. Managed services may hide controller topology from users. Self-managed requires the team to understand and operate the quorum directly.

### 8.3. Upgrading Kafka

Upgrades require planning for brokers, controllers, protocol/metadata versions, clients, and ecosystem integrations.

Pre-upgrade checklist:
- Read the upgrade guide for the exact Kafka release and operator/provider.
- Check current version, target version, and supported upgrade paths.
- Confirm zero unresolved offline or under-replicated partitions.
- Confirm ISR can safely sustain rolling restarts.
- Check disk, CPU, memory, and network headroom.
- Check producer/consumer/Connect/Streams client compatibility.
- Confirm backups/DR and rollback options.
- Upgrade staging before production.
- Choose a maintenance window and notify owners.

During rolling upgrades:
1. Follow the exact order required by release documentation.
2. Restart or upgrade brokers/controllers in supported batches.
3. Wait for nodes to rejoin and replicas to catch up.
4. Check ISR, offline partitions, request latency, and consumer lag.
5. Halt rollout if the cluster loses quorum, ISR drops, or latency breaches thresholds.
6. Advance only when health gates pass.

Do not bundle multiple major changes into the same upgrade. Changing Kafka version, storage class, TLS CA, and scaling brokers together makes diagnosing instability far harder.

### 8.4. Operator upgrades and Kafka upgrades are two separate layers

With operators, distinguish:
- Operator/CRD version.
- Kafka broker/controller version.
- Component versions such as Connect, Schema Registry, and MirrorMaker.
- Kubernetes, CNI, and CSI versions.

Upgrading the operator can alter CRDs, reconciliation logic, init containers, or Pod templates, triggering rolling restarts. Upgrading Kafka components follows its own upgrade path. Always consult compatibility matrices and upgrade ordering for each product.

### 8.5. Managed service maintenance

With managed services, the provider may proactively run maintenance and broker upgrades. Users must:
- Track maintenance notices and version lifecycles.
- Know whether clusters auto-upgrade or require version selection.
- Check client compatibility and deprecations.
- Understand maintenance windows, failover, and connection reset behavior.
- Test client retry/reconnect behavior.
- Verify service SLAs, support plans, and escalation paths.

Provider-managed infrastructure changes do not absolve applications from testing.

## 9. Scaling Clusters and Balancing Data

### 9.1. Scale up and scale out

- **Scale up:** increase CPU, RAM, or storage on existing nodes/brokers where supported.
- **Scale out:** add brokers/nodes to expand capacity or spread load.
- **Partition reassignment:** move replicas/leaders between brokers to balance data.
- **Topic partition expansion:** increase a topic's partition count, impacting key mapping and ordering assumptions.

Adding brokers does not automatically distribute all partitions evenly. Reassignment or balancing tooling is required. Increasing topic partitions also does not boost throughput automatically if consumers, key skew, or downstream systems are the bottleneck.

### 9.2. Scaling with an operator

Operators may support adding/removing node pools or broker replicas via product APIs. Some integrate Cruise Control to generate partition-balancing proposals.

Before scaling:
- Check target capacity and broker utilization.
- Check replica placement and rack awareness.
- Define acceptable data movement rates.
- Throttle reassignments to prevent network/disk saturation.
- Monitor ISR and leader movement.
- Confirm volumes/PVCs are properly provisioned.
- Assess rollback paths if scaling is interrupted.

When scaling down, move replicas off brokers before removing nodes. Deleting Pods or PVCs directly does not replace broker decommissioning.

### 9.3. Scaling on a managed service

Managed services may allow raising broker counts, capacity units, storage, or throughput tiers. Scaling mechanics depend on cluster type and provider.

Verify:
- Whether changes cause rolling restarts or connection resets.
- Whether partition reassignment runs automatically.
- When new capacity takes effect.
- Whether quotas cap broker/partition counts.
- Whether billing increases per broker, storage, throughput, or data transfer.
- Whether scaling down reduces redundancy or triggers rebalances.

## 10. Storage, Durability, and Recovery

### 10.1. Persistent storage is part of the architecture

Kafka writes logs to disk and leverages the OS page cache. When self-managed or running on Kubernetes:
- Use stable storage with consistent latency/throughput.
- Monitor disk usage, disk latency, queue depth, and filesystem health.
- Ensure disk capacity includes headroom for retention, compaction, and reassignment.
- Plan disk replacement and broker recovery workflows.
- Avoid sharing log volumes with uncontrolled I/O workloads.
- Test volume mounts/reattachments and recovery when nodes fail.

With operators, PVCs have their own lifecycles. Know whether deleting a Kafka CR keeps or deletes PVCs, what reclaim policy applies, and whether storage resizing is supported. Never assume updating `size` in a manifest always expands volumes; it depends on storage class, CSI, and operator.

### 10.2. Replication is not backup

Kafka replication protects data against broker failures within the same cluster per replication factor and ISR policies. It does not protect against:
- Accidental topic deletion.
- Applications producing bad data.
- Retention deleting expired data per policy.
- Cluster-wide ACL/config mistakes.
- Loss of an entire region or cloud account.
- Logical corruption replicated across all replicas.

Implement backup/restore or cross-cluster replication strategies. Streaming platforms commonly use MirrorMaker 2, Cluster Linking, or equivalent replication services depending on compatibility and vendor.

### 10.3. DR must cover metadata and the ecosystem

Copying records alone does not make a DR plan complete. Include:
- Topic and partition configurations.
- ACLs, users, service identities, and quotas.
- Schema Registry subjects and compatibility policies.
- Kafka Connect connector configs and offsets.
- Kafka Streams application state/changelogs and reset/rebuild plans.
- Consumer group offsets if failover must resume from aligned positions.
- Secrets, certificates, and network/DNS endpoints.
- Runbooks to fail producers/consumers over to the target cluster.
- Failback procedures to return to the primary cluster after recovery.

Clearly define RPO, RTO, acceptable data-loss windows, and safeguards against application-level split-brain during region failovers.

### 10.4. Testing DR

A DR plan is reliable only when rehearsed:
1. Pick a scenario: broker loss, AZ loss, or region loss.
2. Measure detection and failover decision time.
3. Check replication lag prior to failover.
4. Switch producers/consumers and verify auth/ACLs.
5. Reconcile record counts, key ordering, and consumer offsets.
6. Verify Connect/Streams and schema dependencies.
7. Measure actual RPO/RTO.
8. Document manual steps and automate repeatable tasks.
9. Rehearse failback separately.

## 11. Security and Governance by Deployment Model

### 11.1. Self-managed

The team owns:
- TLS certificate issuance/rotation.
- SASL mechanisms and credential provisioning.
- ACL authorizer and principal mappings.
- Broker listener/network exposure.
- Secret storage and file permissions.
- Audit logs, vulnerability patching, and access reviews.

### 11.2. Kubernetes operator

Beyond Kafka security, protect the Kubernetes control plane:
- RBAC governing who can modify Kafka CRs.
- Namespace isolation and network policies.
- Secret encryption at rest and secret access controls.
- Operator service accounts and least privilege.
- Admission policies for images, resource limits, and security contexts.
- Git-reviewed CR change workflows.
- Certificate rotation and knowing whether the operator restarts workloads.

Anyone permitted to edit a Kafka CR can indirectly alter broker images, listeners, storage, or ACLs. Kubernetes API permissions can therefore equate to effective Kafka administrative privileges.

### 11.3. Managed service

Verify:
- IAM/RBAC and API key ownership.
- Private endpoints/VPC peering/PrivateLink options.
- TLS and SASL/IAM authentication.
- ACLs and cluster-level roles.
- Audit logs and access histories.
- Data residency and encryption at rest.
- Key management and certificate rotation.
- Vendor support access and compliance scope.

Managed services handle OS/broker patching, yet users still guard client credentials, application secrets, schemas, and topic permissions.

## 12. Monitoring and Incident Response

Regardless of model, Kafka dashboards should cover at least:

| Group | Signals |
|---|---|
| Broker availability | Broker up/down, request errors, network connections |
| KRaft | Controller leader, quorum health, metadata lag |
| Replication | Under-replicated partitions, offline partitions, ISR shrinks/expands |
| Storage | Disk usage, disk latency, disk errors, log directory failures |
| JVM | Heap, GC pauses, CPU, thread counts |
| Requests | Produce/Fetch latency, request queues, handler idle |
| Consumer | Consumer lag, rebalances, commit failures |
| Capacity | Bytes in/out, messages/sec, partition counts, connection counts |
| Security | Authentication failures, authorization denials, certificate expiry |
| Platform | Pod restarts, PVC mounts, node pressure, operator reconcile errors |

Operator statuses and provider health dashboards form part of monitoring, but they do not replace Kafka-level and application-level metrics.

### 12.1. Runbook when operator reconciliation fails

1. Inspect CR `status`/`conditions`.
2. Check operator Pod, logs, and RBAC permissions.
3. Check CRD version, schema validation, and Kubernetes events.
4. Check Pod status, init containers, image pulls, and readiness probes.
5. Check PVCs/PVs, storage classes, attach/mount state, and capacity.
6. Check DNS, Services, listeners, and certificates.
7. Cross-check Kafka broker/controller logs.
8. Never delete PVCs or force-delete Pods before understanding broker and data state.

### 12.2. Runbook when a managed service experiences an incident

1. Check provider service health and region status.
2. Inspect cluster metrics and quotas.
3. Check client connections, DNS, TLS, auth, and API errors.
4. Scope impact by topic, partition, producer, and consumer group.
5. Check consumer lag and retry storms.
6. Open a support ticket per support plan if provider-side issues appear.
7. Execute DR failover per plan if RTO requires it.
8. Post-incident, reconcile data and consumer offsets.

### 12.3. Runbook when a self-managed broker fails

1. Identify which broker/controller failed and start time.
2. Check KRaft quorum before restarting multiple nodes.
3. Inspect disks, filesystems, memory, GC, CPU, and network.
4. Check offline/under-replicated partitions and ISR.
5. Inspect log directories and broker logs.
6. Recover nodes one by one per runbook.
7. Wait for replica catch-up before making further changes.
8. Document root cause and update capacity/alerts.

## 13. Cost and Total Cost of Ownership (TCO)

Never compare VM prices against managed cluster prices alone. Compare all components over the same time horizon.

| Component | Self-managed | Operator | Managed service |
|---|---|---|---|
| Compute/brokers | VMs or bare metal | Node/Pod capacity | Cluster or capacity fees |
| Storage | Disks, RAID, volumes | PVCs, CSI, storage backend | Service storage pricing |
| Network | Load balancers, cross-AZ | Kubernetes networking, LBs | Data transfer, private connectivity |
| Platform | OS, monitoring, automation | Kubernetes control plane, CNI/CSI | Usually included in service |
| Engineering | Kafka SRE and on-call | Kafka + Kubernetes SRE | Platform/app integration |
| Support | Internal or vendor | Kubernetes and operator support | Service support plan |
| DR | Secondary cluster, replication | Secondary cluster and storage/network | Secondary region, replication add-on |
| Lock-in | Lower with standard Apache Kafka | CRD/operator dependency | Provider APIs, quotas, and features |

Include workload profiles in cost modeling:
- Average and peak throughput.
- Retention and storage growth.
- Egress/cross-region traffic.
- Partition and connection counts.
- Compression and replication factors.
- Number of dev/test/staging/prod environments.
- SLA, RPO/RTO, and support response times.

Managed services may carry higher direct fees while reducing engineering/on-call costs. Self-managed can be cheaper at scale with the right team and infrastructure. Operators sit in the middle: self-managed platform with partial Kafka lifecycle automation.

## 14. Evaluation Process Before Deciding

### 14.1. Gather requirements

Document:
- Workload throughput, peaks, and growth forecasts.
- Message sizes, retention, partition counts, and replication.
- Producer/consumer concurrency and client libraries.
- Transactions, compaction, tiered storage, or specialized features.
- Security, data residency, auditing, and compliance.
- Availability, RPO/RTO, and multi-region needs.
- Network locations of producers/consumers.
- Skillsets, on-call coverage, and support expectations.
- Compute/storage/network/engineering budgets.

### 14.2. Validate with a proof of concept

Run the same representative workload across two or three candidate models:
- Provisioning and deployment time.
- Throughput and p95/p99 latency.
- Broker/client metrics and consumer lag.
- Rolling restart/upgrade behavior.
- Scale out and partition reassignment.
- Broker/node/AZ failures.
- TLS/SASL/ACL and credential rotation.
- DR/failover/failback.
- Billing and data transfer costs.
- Data/config exportability if leaving the platform.

Do not test only happy-path produce/consume. Test failures, maintenance, and recovery.

### 14.3. Decision scorecard

Score 1–5 and weight according to organizational priorities:

| Criterion | Suggested weight | Key question |
|---|---:|---|
| Control/customization | 15% | Are broker-level configs or hardware controls needed? |
| Operational capability | 20% | Can the team staff on-call and recover clusters? |
| Reliability/DR | 20% | Are RPO/RTO targets met under failure tests? |
| Compatibility | 15% | Are required features/clients/APIs fully supported? |
| Security/compliance | 10% | Are network, identity, residency, and audit requirements met? |
| TCO | 15% | What is the 3-year total cost including staff and data transfer? |
| Portability | 5% | Can clusters be migrated or data exported? |

Weights are illustrative. For systems handling sensitive data or strict regulatory rules, security/compliance can act as a pass/fail gate rather than a weighted score.

## 15. Common Anti-Patterns

- **Choosing self-managed for cheap VM prices:** ignores on-call, upgrades, DR, and engineering costs.
- **Choosing an operator thinking no Kafka SRE is needed:** operators still require Kafka and Kubernetes expertise.
- **Choosing a managed service without testing compatibility:** some APIs/configs/features differ from self-hosted clusters.
- **Assuming providers manage consumer lag:** providers manage infrastructure; application teams still own consumer behavior.
- **Deleting Pods/PVCs to fix errors:** can disrupt service or lose data without understanding lifecycles.
- **Editing operator-managed resources directly:** reconciliation overwrites manual changes.
- **Upgrading operator and Kafka simultaneously without following guides:** can trigger unexpected rolling restarts.
- **Scaling brokers without reassigning partitions:** new brokers sit idle while old brokers remain overloaded.
- **Treating replication as backup:** accidental deletions or bad writes propagate to replicas.
- **Never testing failover:** RPO/RTO on paper can differ drastically from reality.
- **Ignoring egress costs:** cross-region replication or cross-cloud consumers can spike bills.
- **Leaving vendor lock-in unmanaged:** proprietary APIs, schemas, IAM, or connectors complicate future migrations.

## 16. Production Checklist by Model

### Self-managed
- [ ] Clear owners and on-call for brokers, controllers, and storage.
- [ ] Automation for provisioning, config, and upgrades.
- [ ] Capacity plans and disk replacement runbooks.
- [ ] Monitoring for ISR, KRaft quorum, request latency, and consumer lag.
- [ ] TLS/SASL/ACLs, secret rotation, and auditing.
- [ ] DR cluster, replication, and failover tests.
- [ ] Version matrix for Kafka, JDK, and clients.

### Kubernetes operator
- [ ] Kubernetes, CNI, CSI, and storage classes tested for stateful workloads.
- [ ] Operator and CRD versions verified in compatibility matrix.
- [ ] GitOps/reviews for Kafka CRs and strict RBAC.
- [ ] Broker/controller placement across fault domains.
- [ ] PVC retention/resize/recovery mechanics understood.
- [ ] Rolling update workflows and health gates defined.
- [ ] Monitoring combines Kafka metrics with operator status.
- [ ] Tested behavior when the operator or Kubernetes control plane is temporarily unavailable.

### Managed service
- [ ] Feature/API compatibility verified.
- [ ] Regions, AZs, network paths, and data residency aligned.
- [ ] IAM/ACLs, TLS, and secret lifecycles designed.
- [ ] Quotas, message size, partition, and throughput limits known.
- [ ] Maintenance, upgrades, and service SLAs understood.
- [ ] Metrics, audit logs, and support escalation configured.
- [ ] Egress, cross-region, and storage costs estimated.
- [ ] DR/failover/failback rehearsed.

## 17. Conclusion

Self-managed offers maximum control but requires owning everything from OS, storage, and KRaft to upgrades, security, monitoring, and DR. Kubernetes operators turn many lifecycle tasks into declarative reconciliation, yet organizations still operate Kubernetes, storage, networking, and Kafka semantics. Managed services remove broker infrastructure toil, while applications still own topics, data contracts, clients, ACLs, consumer lag, quotas, costs, and DR.

Choose the model matching operational maturity, required control, feature compatibility, compliance, and total cost of ownership. Whichever model you select, validate it with production-like workloads, rolling maintenance, broker/AZ failures, and DR drills before entrusting critical data to the cluster.

## References

- Apache Kafka 4.4 — Operations: https://kafka.apache.org/44/operations/
- Apache Kafka 4.4 — KRaft: https://kafka.apache.org/44/operations/kraft/
- Strimzi 0.45.2 — Deploying and Managing: https://strimzi.io/docs/operators/0.45.2/deploying
- Confluent for Kubernetes — Upgrade overview: https://docs.confluent.io/operator/current/co-upgrade-overview.html
- Confluent Cloud — Create a Kafka cluster: https://docs.confluent.io/cloud/current/clusters/create-cluster.html
- Confluent Cloud — Overview: https://docs.confluent.io/cloud/current/overview.html
- Amazon MSK — How it works: https://docs.aws.amazon.com/msk/latest/developerguide/msk-cluster-management.html
