# Recovering the Control Plane and Verifying Workloads After an Outage

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, the control plane manages the desired state of the cluster, exposes the Kubernetes API, and orchestrates scheduling, creation, and replacement of workloads. When the API server, etcd, or controllers fail, operators may lose the ability to mutate cluster state even if some running containers continue serving traffic.

Recovering the control plane restores cluster management and orchestration capabilities. That alone does not prove application data is intact, all Pods are Ready, or business requests are succeeding. Once the control plane returns, you must verify nodes, networking, storage, controllers, workloads, and data layer by layer.

## 1. What Components Make Up the Control Plane?

Primary Kubernetes control plane components:

| Component | Role | On Failure |
|---|---|---|
| kube-apiserver | API gateway, authentication, authorization, admission, and reading/writing cluster state | `kubectl` and controllers cannot reach the API; state mutations are disrupted |
| etcd | Key-value store holding cluster state | Losing quorum prevents the cluster from performing required write operations |
| kube-scheduler | Selects nodes for unassigned Pods | New Pods remain Pending because they are not scheduled |
| kube-controller-manager | Runs controllers reconciling actual state toward desired state | Deployment, Node, Job, and many other controllers stop reconciling |
| cloud-controller-manager | Integrates with cloud providers for nodes, routes, load balancers, and volumes per provider | Certain cloud operations and infrastructure status updates are impacted |

In self-managed clusters, control plane components often run as static Pods managed by kubelet from manifests on control plane nodes. Managed Kubernetes may abstract most of these operations, with the provider responsible for part or all of the control plane.

## 2. Understanding the Real Impact of a Control Plane Outage

A control plane outage does not mean all running containers immediately stop. Kubelet and the container runtime on worker nodes can keep running containers according to previously received state. Existing network dataplanes can also continue forwarding traffic.

However, when the API server or control plane is down:

- Operators cannot read or update objects via the Kubernetes API.
- The scheduler cannot assign nodes to new Pods.
- Controllers cannot create replacement Pods or adjust replicas toward desired state.
- Node heartbeats and status updates are disrupted.
- EndpointSlices, autoscaling, rollouts, and API-dependent operators stop updating.
- New Secrets, ConfigMaps, or configuration changes cannot be distributed normally.
- Workloads may keep serving for a period, yet self-healing and mutation capabilities are degraded.

Severity depends on which component failed, outage duration, local node caches/state, and how networking/storage are implemented. Inspect layer by layer instead of assuming applications are completely dead or completely healthy.

## 3. Distinguishing API Server, etcd, and Controller Failures

Not every `kubectl` error requires restoring etcd. Isolate the fault before choosing an action:

| Symptom | Likely Area to Check | Initial Action |
|---|---|---|
| API endpoint timeout or TLS error | Load balancer, DNS, certificates, network, `kube-apiserver` | Check path to the API and API server logs |
| API server runs but returns storage read/write errors | etcd endpoints, quorum, certificates, disk latency | Check etcd health and member status |
| API reads objects but new Pods stay unassigned | `kube-scheduler`, scheduling constraints | Check scheduler health, leader, and events |
| Replicas not recreated despite healthy API | `kube-controller-manager`, controller state | Check controller-manager status and logs |
| Node Ready/status stale or not updating | kubelet, API connectivity, controller-manager | Check node leases, kubelet, and networking |
| Cloud LoadBalancer/routes/volumes not updating | `cloud-controller-manager` or provider integration | Check controller and cloud permissions |

If etcd is healthy and holds quorum, do not restore a snapshot merely because the API server is down. Unnecessary restores can wipe out valid changes made after the snapshot timestamp.

## 4. etcd Quorum and Why It Matters

etcd uses Raft to maintain consistent replicas. An etcd cluster needs quorum to accept writes. With $N$ members, quorum is an integer strictly greater than half:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Members | Required Quorum | Tolerable Member Losses While Keeping Quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

A three-member cluster tolerates one failed member if the remaining two can still communicate and synchronize. Losing two members loses quorum, preventing safe writes.

Do not add members arbitrarily during an outage. Each extra member increases replication overhead and shifts quorum math. For HA, three or five members are commonly chosen to balance fault tolerance and cost; place members across independent failure domains to minimize correlated loss.

## 5. Control Plane HA and Failure Domains

An HA control plane typically includes:

- Multiple `kube-apiserver` instances behind a stable endpoint such as a load balancer.
- Multiple scheduler and controller-manager instances using leader election so only one active leader handles each role.
- An etcd cluster with an odd number of members distributed across appropriate failure domains.
- Securely managed certificates, configurations, and backups.
- Dedicated monitoring for API latency, etcd quorum, disk latency, and controller health.

HA reduces the risk that a single machine failure takes down cluster management, yet it does not replace backups. If etcd members suffer correlated corruption, data deletion, or prolonged quorum loss, disaster recovery is still required.

Do not place all etcd members in the same zone or shared storage failure domain if the goal is zone fault tolerance. However, excessive geographic spread increases replication latency; placement must satisfy both quorum goals and Raft latency requirements.

## 6. Determining Incident Scope and Severity

When control plane anomalies are detected:

1. Record the start time, symptoms, and most recent changes.
2. Check whether the API endpoint is reachable.
3. Check the health of every API server instance and etcd member.
4. Determine whether the scheduler/controller-manager is running and holds a leader lease.
5. Check whether existing nodes continue running containers and updating heartbeats.
6. Check whether application traffic, DNS, Services, and storage still operate.
7. Classify the incident: single-instance failure, quorum loss, data corruption, or total control plane loss.
8. Activate runbooks and incident roles matching severity.

During investigation, avoid unnecessary cluster changes. Pause deployment pipelines, manual autoscaling, or maintenance actions that increase unreconciled mutations. Preserve logs, snapshots, audit events, and infrastructure state before destructive recovery actions.

## 7. Layered Recovery Sequence

General sequence for self-managed clusters:

1. Restore networking, DNS, load balancers, and control plane machines.
2. Restore etcd quorum, or build a new etcd cluster from a snapshot if quorum is lost.
3. Start and verify `kube-apiserver`.
4. Restore scheduler and controller-manager.
5. Restore `cloud-controller-manager` and necessary integrations.
6. Verify node heartbeats, node conditions, and system DaemonSets.
7. Verify CNI, CSI, DNS, Services, and EndpointSlices.
8. Verify Deployments, StatefulSets, Jobs, HPA, PDBs, and other workloads.
9. Verify data, dependencies, and business outcomes.
10. Reopen traffic and pipelines in stages.

This is a logical sequence, not a universal command script for all platforms. For managed Kubernetes, follow the provider's recovery procedure and never manually alter provider-managed control plane components.

## 8. Recovering When Only kube-apiserver Fails

If etcd retains quorum and consistent data, prioritize restoring the API server:

- Check API server processes/static Pods, logs, and container state.
- Check load balancer endpoints, target health, and ports.
- Check certificates, SANs, CA chains, and expiration dates.
- Check encryption provider configuration and KMS connectivity if encryption at rest is enabled.
- Check connectivity to etcd, client certificates, and network ACLs.
- Check whether admission webhooks are timing out or hanging API requests.
- Check API server flags, manifests, and resource pressure.

Once the API server responds, inspect `/livez` and `/readyz`. Readiness only confirms the API server passes its configured health checks to accept requests; other components still need verification.

Do not restore etcd when the problem lies only in a load balancer, certificate, or API server. A snapshot restore rolls cluster state backward and discards objects created after the snapshot.

## 9. Recovering Scheduler and Controller Manager

If the API server works yet new Pods are not scheduled, inspect:

- `kube-scheduler` process and logs.
- Leader election lease in `kube-system`.
- Scheduler profiles, plugins, and configuration.
- Node readiness, allocatable resources, taints, affinity, and quotas.
- Pod events for `FailedScheduling`.

If Deployments fail to create replicas, Jobs do not run, or Node conditions go unreconciled, inspect `kube-controller-manager`:

- Process/static Pod and logs.
- Leader election.
- API server connectivity.
- Controller flags and configuration.
- Admission or API errors blocking controller updates.

Scheduler and controller-manager do not keep authoritative desired state in memory; they read objects from the API and continuously reconcile. On restart, they resume from state stored in etcd via the API server. You do not need to recreate every Deployment if objects in etcd are intact.

## 10. When etcd Loses One Member While Retaining Quorum

If a three-member cluster loses one member, the remaining two can retain quorum. In this case, aim to recover or replace only the failed member per etcd procedures rather than restoring the entire cluster from a snapshot.

High-level workflow:

1. Check endpoint health, member list, alarms, and logs.
2. Determine whether the failed member, its data, and its disk can be recovered.
3. Confirm the remaining two members hold quorum and replicate stably.
4. Per your etcd version guide, remove the faulty member and add a replacement member; prefer the learner mechanism if supported by your version/setup.
5. Initialize the new member with proper peer URLs and a fresh data directory.
6. Wait for the member to catch up on logs and become healthy.
7. Re-verify quorum, endpoint health, and alarms.

Do not delete data directories or re-add members with guessed settings. Incorrect membership changes can break quorum on an otherwise functioning cluster.

## 11. When etcd Loses Quorum

When quorum is lost, etcd cannot accept new writes. If old members cannot be recovered to regain quorum, disaster recovery usually requires bootstrapping a new etcd cluster from a verified snapshot.

Key principles:

- Select the most recent valid snapshot prior to the outage.
- Verify etcd version and compatibility with the Kubernetes control plane.
- Restore all members of the new cluster from the same snapshot with a fresh cluster identity.
- Isolate old members so the old and new clusters never run simultaneously and cause split-brain.
- Use exact peer URLs, member names, data directories, and TLS configuration.
- After restore, start the API server pointing to the new etcd endpoints.
- Verify objects, revisions, encryption, and controllers before reopening traffic.

Do not restore a snapshot on a single member and join it to old members that were not restored identically. A new cluster must have consistent membership and cluster identity.

## 12. Scheduled etcd Backups

etcd snapshots are a vital part of Kubernetes control plane backups. With etcd v3, example TLS-authenticated snapshot creation:

~~~~bash
ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt \
  --key=/etc/kubernetes/pki/etcd/healthcheck-client.key \
  snapshot save /secure-backup/etcd-snapshot.db
~~~~

Paths and certificates above illustrate one kubeadm/self-managed deployment pattern. Use endpoints and credentials matching your real cluster; never leak private keys into scripts or logs.

Verify the snapshot using tools matching your etcd version:

~~~~bash
etcdutl snapshot status /secure-backup/etcd-snapshot.db --write-out=table
~~~~

Snapshots must be stored off the node/volume running etcd, encrypted at rest, access-restricted, and verified periodically. Backups inside the same failure domain as the cluster can be lost alongside the cluster.

## 13. Restoring an etcd Snapshot

For etcd releases using `etcdutl`, restore generally looks like:

~~~~bash
etcdutl snapshot restore /secure-backup/etcd-snapshot.db \
  --name <member-name> \
  --data-dir <new-data-directory> \
  --initial-cluster <member-map> \
  --initial-cluster-token <new-cluster-token> \
  --initial-advertise-peer-urls <peer-url>
~~~~

This is an illustrative template; restore flags and tools depend on the etcd version. Follow the official documentation for the exact binary in use. For multi-member clusters, every member must be restored from the same snapshot with consistent new membership settings and its own data directory.

Some etcd versions support bumping revisions and marking compacted during snapshot restore. These options help handle scenarios where the restored cluster's revision is lower than the revision Kubernetes informers/clients observed prior to the outage. Use them strictly according to your etcd version docs and Kubernetes procedures; do not invent unsupported flags.

Never run restore against a data directory currently in use by etcd. Stop old processes, preserve a copy of the data for investigation if needed, restore into a new directory, and verify ownership/permissions before starting.

## 14. What etcd Snapshots Exclude

An etcd snapshot holds Kubernetes object state stored in etcd, not a full backup of all application data or external infrastructure configuration.

Items needing separate backup:

| Component | Examples | Why Separate Backup Is Needed |
|---|---|---|
| PersistentVolume data | Database files, uploads, PVC state | etcd stores only PVC/PV objects, not block/file data |
| External databases | Managed SQL/NoSQL | Reside outside etcd |
| Object storage | Buckets, blobs, archives | Not snapshotted with etcd |
| Encryption keys/KMS | Secret encryption keys | Snapshots may hold encrypted data; without keys they cannot be decrypted |
| PKI and certificates | CA, API server, etcd, kubelet certs | Needed for mutual authentication across components |
| Static Pod manifests/config | API server, scheduler, controller-manager, etcd | May live on node filesystems rather than etcd objects |
| CNI/CSI configuration | Plugin configs, driver credentials | Required for network/storage operation |
| DNS/LB/cloud infrastructure | API endpoint, load balancer, firewall, IAM | Infrastructure outside the object store may need rebuilding |
| Registry artifacts | Container images and charts | Workloads need images to restart |

Your backup strategy must link etcd snapshots with PV backups and external system backups at consistent application checkpoints or via consistent workflows. If only etcd is restored, Kubernetes may show a PVC as Bound while the actual data is missing or out of sync.

## 15. Protecting Snapshots, Encryption Configuration, and Secrets

etcd snapshots can contain Secrets and sensitive data. Even with encryption at rest enabled, treat snapshots as sensitive assets:

- Encrypt backups using a managed mechanism.
- Restrict which users and workloads can read snapshots.
- Store encryption configuration and key recovery material independently under strict protection.
- If using KMS, verify KMS reachability and plugin version during recovery.
- Never print credentials, private keys, or snapshot contents into logs.
- Use immutable/offline backups when the threat model demands it.
- Audit snapshot creation, download, restore, and deletion actions.

If a restored snapshot contains Secrets encrypted with an old provider key while the API server runs with a different key/config, the API may fail to decrypt data. Preserve the exact matching encryption provider configuration and key material.

## 16. Restoring the API Endpoint and Certificates

Once etcd is ready, `kube-apiserver` must connect to the right endpoints and authenticate with etcd. Common issues:

- Expired API server certificates.
- SANs missing the DNS name/IP of the current endpoint.
- Mismatched CA or client certificates.
- Load balancer pointing to old instances or wrong ports.
- Firewalls/security groups blocking connections.
- API server using an incompatible encryption configuration.
- Static Pod manifests pointing to old data directories or endpoints.

With kubeadm, inspect component status via static Pods, kubelet, and manifests in the control plane config directory. Do not rotate certificates or edit manifests across all nodes at once before identifying the root cause and rollback plan.

## 17. Verifying API Server Readiness

Once the API endpoint responds:

~~~~bash
# Inspect detailed health checks
kubectl get --raw='/livez?verbose'
kubectl get --raw='/readyz?verbose'

# Verify API discovery and basic objects
kubectl version
kubectl get --raw='/api'
kubectl get namespaces
~~~~

`/livez` indicates the API server process is alive; `/readyz` indicates the API server is ready to serve requests per its configured health checks.

Continue checking API server logs, request latency, error rates, admission webhooks, and audit logs. An API server returning HTTP 200 on health endpoints does not yet prove etcd, scheduler, and controller-manager are healthy.

## 18. Verifying etcd After Recovery

With a compatible `etcdctl`, check:

~~~~bash
ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=<ca-file> \
  --cert=<client-cert> \
  --key=<client-key> \
  endpoint health --cluster

ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=<ca-file> \
  --cert=<client-cert> \
  --key=<client-key> \
  endpoint status --cluster --write-out=table

ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=<ca-file> \
  --cert=<client-cert> \
  --key=<client-key> \
  member list --write-out=table
~~~~

Verify:

- All expected endpoints are healthy.
- Member list matches the intended cluster configuration.
- A leader is elected and followers are caught up.
- No alarms such as `NOSPACE` remain active.
- Disk latency, fsync, and network replication are stable.
- Snapshot revision and data match expectations per the runbook.

Do not clear alarms or compact data merely to make status turn green. Find the root cause, free space, or follow etcd maintenance procedures first.

## 19. Verifying Scheduler and Controller Manager

Once the API server and etcd are healthy:

- Inspect control plane Pods in `kube-system` if self-managed.
- Check scheduler/controller-manager logs.
- Confirm leader election leases show a single active leader as designed.
- Verify Pending Pods are being processed by the scheduler.
- Verify Deployments missing replicas get new Pods created by controllers.
- Verify Jobs/CronJobs resume creating and completing tasks.
- Verify Node conditions and leases/heartbeats are updating.

Example:

~~~~bash
kubectl get pods -n kube-system -o wide
kubectl get leases -n kube-system
kubectl get events -A --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~~

Lease names and Pod labels vary by installation. Never conclude a controller is broken solely from Pod names; check logs, leases, metrics, and actual reconciliation behavior.

## 20. Verifying Nodes and System DaemonSets

Check each node:

~~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
~~~~

Inspect `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, taints, allocatable resources, and heartbeats. Nodes may remain NotReady after control plane recovery if kubelet cannot connect, certificates failed, the runtime crashed, or CNI is not operating.

Check critical DaemonSets:

~~~~bash
kubectl get daemonsets -A
kubectl get pods -n kube-system -o wide
~~~~

Specifically verify CNI, CSI node plugins, DNS, proxy/dataplane, log agents, and metrics agents. Do not check only Running Pod counts; verify desired/current/ready counts and agent logs.

## 21. Verifying Networking, DNS, and Services

After a control plane outage, Pods may still be running while EndpointSlices or network controllers needing reconciliation have gone stale.

Check:

- CoreDNS Pods and Service are Ready.
- Pods can resolve internal service DNS names.
- EndpointSlices contain Ready endpoints for critical Services.
- NetworkPolicies and CNI agents are operating.
- Ingress/Gateway/LoadBalancer targets point to valid endpoints.
- Pods across nodes and zones can communicate.

Commands:

~~~~bash
kubectl get services -A
kubectl get endpointslices -A
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl get networkpolicies -A
~~~~

CoreDNS labels vary across distributions; adjust selectors for your cluster. Test from an application Pod using DNS lookups and test requests to Services rather than inspecting only API objects.

## 22. Verifying Storage and Volume Attachments

The control plane may recover before storage is ready. The CSI controller or node plugins may need time to reconcile volume attachments.

Check:

~~~~bash
kubectl get storageclasses
kubectl get pvc -A
kubectl get pv
kubectl get volumeattachments
~~~~

Verify PVCs are Bound, Pods mount volumes cleanly, filesystem permissions are intact, and data reads/writes properly. For databases, verify replication, quorum, recovery logs, and consistency using database-native tools.

Do not delete `VolumeAttachment` objects or force-detach volumes just to push a Pod to Running. If the old node is still writing, that can create two writers and corrupt data.

## 23. Verifying Workloads Post-Incident

For every critical application, check:

| Layer | What to Verify | Evidence |
|---|---|---|
| Desired state | Correct replica count, image, and config | Deployment/StatefulSet spec |
| Pod health | Pods Ready, no abnormal restarts | Pod conditions, restart counts, logs |
| Rollout | Revision and rollout completed | rollout status, ReplicaSets |
| Service | Endpoints Ready and traffic reachable | EndpointSlices, synthetic requests |
| Dependencies | Database, cache, broker reachable | Health checks and application metrics |
| Storage | PVCs mounted and data intact | Volume status, checksums, application validation |
| Autoscaling | HPA metrics and desired replicas reasonable | HPA conditions, metrics API |
| Disruption policy | PDB selectors and allowed disruptions accurate | PDB status |
| Batch work | Jobs/CronJobs neither skipped nor duplicated | Job status, execution ledger |
| Business outcome | Transactions and business data accurate | Reconciliation and business SLIs |

Basic commands:

~~~~bash
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pods -A -o wide
kubectl get jobs,cronjobs -A
kubectl get hpa,pdb -A
kubectl rollout status deployment/<deployment-name> -n <namespace>
~~~~

Pod Running does not equal Ready. Pod Ready does not prove business transactions succeed. Combine Kubernetes status with metrics, logs, traces, and business validation.

## 24. Verifying Data and Business Correctness

Restoring etcd can roll Kubernetes objects back to a point before the outage. If application systems kept writing data while the control plane was unavailable, application data may be newer than the etcd snapshot. Both systems must be reconciled.

Examples:

- A transaction committed in the database while the Pod could not update Job status due to an API server outage.
- A consumer processed a message while an execution record in a Kubernetes custom resource went un-updated.
- A PVC received writes after the snapshot timestamp; the etcd snapshot only saved volume metadata.
- An operator restored an object to an earlier state and could replay side effects when reconciling again.

Inspect idempotency keys, transaction logs, message offsets, checkpoints, database replication, and audit records. Never automatically re-run every Job or operator action before verifying which tasks already completed.

## 25. Backup and Disaster Recovery Plan

A control plane DR plan should include:

- Scheduled etcd snapshots and off-cluster copies.
- Snapshot status/hash checks and regular restore drills.
- Certificate authorities, certificates, private keys, and bootstrap credentials.
- Encryption provider configuration and KMS recovery paths.
- Static Pod manifests, control plane flags, and cluster configurations.
- API endpoint DNS/load balancers and firewall rules.
- CNI/CSI, admission webhooks, CRDs, and operator manifests.
- PV backups/snapshots and external database/object store backups.
- Container images, Helm charts, and GitOps repositories.
- Lists of owners, escalation paths, runbooks, and recovery contacts.
- RPO/RTO for the control plane and each critical application.

RPO defines acceptable data loss in time; RTO defines the target duration to restore service. An etcd snapshot's RPO does not automatically equal a database's or PV's RPO. Each data system needs its own targets and procedures.

## 26. Regular Recovery Testing

Untested backups are not proof of recoverability. Conduct drills in an isolated environment:

1. Select a snapshot and record its timestamp, etcd version, and cluster version.
2. Provision a recovery environment disconnected from production traffic.
3. Restore etcd per the runbook with proper membership configuration.
4. Start the API server and control plane components.
5. Verify APIs, nodes, CRDs, Secret decryption, and controllers.
6. Restore PVs/external databases into the test environment.
7. Run workload checks and business validation.
8. Measure actual elapsed time and data loss.
9. Document failed steps, update runbooks, and train on-call engineers.

Never run restore drills directly on a live serving production cluster. Use a separate environment, dedicated credentials, and protected snapshots.

## 27. Traffic Reopening Workflow

After control plane and workloads are verified, reopen traffic incrementally:

1. Confirm API server/etcd/controllers remain stable over an observation period.
2. Confirm nodes and system DaemonSets are Ready.
3. Confirm Services, EndpointSlices, DNS, Ingress/Gateway, and NetworkPolicies.
4. Confirm storage, databases, caches, and message brokers.
5. Run smoke tests with internal traffic or a small percentage of traffic.
6. Monitor error rates, latency, saturation, and business SLIs.
7. Gradually increase traffic when no error signals appear.
8. Re-enable deploy pipelines, autoscalers, and automation after checking state.
9. Monitor Job/queue backlogs and process missed schedules idempotently.

If metrics worsen, halt traffic ramp-up and fall back to the latest stable state. Never open 100% traffic simply because all Pods display Running.

## 28. Common Recovery Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Restoring etcd when quorum is healthy | Loses changes newer than the snapshot | Diagnose API/controllers first; restore only when needed |
| Restoring a single member into an old cluster | Inconsistent membership, split-brain risk | Follow member replacement or full new-cluster restore procedure |
| Losing encryption keys/config | API cannot decrypt Secrets | Restore exact matching keys and encryption provider configuration |
| Backing up only etcd | Loss of PV/external database data | Back up each data system independently |
| Opening traffic as soon as API is ready | Workloads or dependencies still unhealthy | Verify nodes, networking, storage, and business health |
| Ignoring PDBs and quorum | Multiple replicas/members disrupted simultaneously | Step sequentially and wait for health stabilization |
| Re-running all Jobs after an outage | Duplicate side effects | Reconcile execution ledgers and idempotency |
| Skipping certificate/clock checks | TLS or authentication failures | Check CAs, SANs, expiry, and time synchronization |
| Keeping snapshots only on-cluster | Backups lost with the same failure domain | Keep independent, immutable/offline copies as needed |

## 29. Control Plane Recovery Checklist

**Isolation**

- Determine whether the fault is at load balancer, API server, etcd, scheduler, or controllers.
- Check networking, DNS, certificates, and control plane nodes.
- Determine whether etcd retains quorum or lost quorum.
- Preserve existing logs, audit records, and snapshots.
- Pause unnecessary mutations during investigation.

**Control Plane Recovery**

- If etcd retains quorum, recover the faulty member or API server per root cause.
- If quorum is lost and members cannot be recovered, restore a new cluster from a verified snapshot.
- Restore encryption keys/config, certificates, and API endpoints.
- Verify etcd health/members/leader.
- Verify API `/livez` and `/readyz`.
- Verify scheduler/controller-manager leaders and reconciliation.

**Workload Verification**

- Nodes Ready and heartbeats updating.
- CNI, CSI, DNS, proxy/dataplane, and DaemonSets operating.
- Deployments/StatefulSets/Jobs matching desired state.
- Service EndpointSlices and synthetic requests succeeding.
- PVCs/PVs attached, data intact, and database quorum healthy.
- HPAs, PDBs, operators, and admission webhooks operating.
- Business data, transactions, and side effects reconciled.

**Reopening Service**

- Run smoke tests and low-volume traffic.
- Monitor SLOs, error rates, latency, and backlogs.
- Ramp up traffic incrementally.
- Re-enable automation and pipelines under supervision.
- Document timeline, measured RPO/RTO, and post-incident lessons.

## 30. Key Takeaways

- The control plane comprises the API server, etcd, scheduler, controller-manager, and cloud-controller-manager.
- When the control plane fails, running containers may continue serving, yet scheduling and reconciliation degrade.
- etcd requires quorum for writes; three members need two healthy members, five need three.
- When the API server fails while etcd is healthy, fix the API path; do not reflexively restore etcd.
- Quorum loss cannot be fixed by arbitrarily joining a restored member into an old cluster; restore consistent membership.
- etcd snapshots do not contain PV data, external databases, object storage, or all infrastructure configs.
- Encrypted Secrets require the exact encryption provider configuration and key material to decrypt after restore.
- `/livez` and `/readyz` verify API server health; you must still verify scheduler, controllers, nodes, and workloads.
- Node Ready, Pod Running, and Job Complete do not prove business data correctness.
- Reliable recovery requires independent backups, restore drills, RPO/RTO targets, and post-incident data reconciliation.

Recovering the control plane only restores cluster management. Only after nodes, networking, storage, workloads, and business data are verified do you have the evidence needed to reopen traffic and resume normal operations.
