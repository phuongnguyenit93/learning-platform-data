# Creating and Protecting etcd Snapshots in a Self-Managed Cluster

In a **self-managed** Kubernetes cluster, the operations team is responsible for backing up and recovering data in **etcd**, the highly consistent state store used by the Kubernetes API server. An incident causing etcd data loss can leave the control plane unaware of the state of Deployments, Services, ConfigMaps, Secrets, RBAC, PVCs, and many other API resources. Pods still running on worker nodes may continue serving some traffic briefly, but the cluster cannot be considered healthy when the API server cannot reach etcd.

This lesson belongs to the **Backup and Recovery** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It focuses on consistent etcd snapshots, protecting backups, and verifying control plane recovery based on the **desired state** principle. The content connects to Pods/Deployments/Services, networking, storage, scheduling, RBAC, and autoscaling: for those controllers to keep reconciling after a disaster, API data and dependent system components must be restored accurately. Actual write/recovery steps should be tested in an isolated environment before entering production runbooks.

After this lesson, learners can:

- Distinguish **stacked** and **external** etcd clusters, identify members/endpoints, and check health and quorum.
- Create consistent snapshots via `etcdctl snapshot save`, read snapshot metadata using `etcdutl`, and generate checksums to detect corruption in transit/storage.
- Build storage policies based on RPO/RTO, encryption, access control, off-cluster copy storage, and periodic restore testing.
- Understand how `etcdutl snapshot restore` creates a new logical cluster, the meaning of member names/peer URLs, revision bumps, and watch compaction in Kubernetes.
- Distinguish full etcd recovery after a disaster from handling a single failed member while the cluster still holds quorum.
- Verify the API server, controllers, workloads, and storage dependencies work after recovery; identify what data is not inside an etcd snapshot.

## 1. What Data Does etcd Hold and Not Hold?

etcd stores most Kubernetes API state as key/value pairs: workload declarations, Service/EndpointSlice details, Secrets, ConfigMaps, RBAC, namespaces, PVs/PVCs, and status updates written by controllers to the API. When the API server is configured to encrypt Secrets at rest, corresponding data is encrypted **before being written to etcd**, and the related decryption keys/configurations may reside **outside etcd** on control plane hosts.

| Component | Included in etcd Snapshot? | Implication for Recovery Plan |
| --- | --- | --- |
| Deployment, StatefulSet, DaemonSet, Job, Service, Ingress/Gateway, HPA, RBAC | Yes, API state stored in etcd | Controllers can resume reconciliation once related components recover |
| Secret/ConfigMap | Yes, values stored in API; encryption depends on cluster config | Snapshots are highly sensitive; protect at the same level as production secrets |
| PV/PVC objects | Yes, declarative metadata and API state | Does **not** mean actual data inside the volume is included |
| PersistentVolume contents, database disks, object storage | No | Requires separate application data snapshots/backups aligned on timestamp and recovery method |
| PKI certificates, control plane private keys on hosts, kubeconfigs, static Pod manifests | Usually no | Requires separate backup of configs/keys outside etcd per policy |
| EncryptionConfiguration and Secret encryption keys on API server | No if stored in files outside etcd | Missing matching keys may prevent the API server from reading Secrets after recovery |
| Local `emptyDir`/container filesystem data, node-only logs | No | Cannot be recovered from etcd snapshots alone |
| External LB infrastructure, DNS outside cluster, network/cloud policies | Incomplete, or not at all | Control plane recovery requires verifying ingress paths and external dependencies |

**etcd snapshots do not replace application backups.** For instance, restoring PVC state to yesterday while the database volume still holds today's data can cause mismatches in metadata, finalizers, bindings, or data. Recovery points and recovery order must be determined across etcd, CSI/PV, databases, and external systems. For business data, a good solution usually combines application-consistent backups, point-in-time recovery (PITR) logs if supported, and separate restore testing.

## 2. etcd Architecture in Self-Managed Clusters

### 2.1. Stacked and External Topologies

```text
Stacked (etcd runs on control-plane nodes)

 control-plane-1          control-plane-2          control-plane-3
 +----------------+      +----------------+      +----------------+
 | kube-apiserver |      | kube-apiserver |      | kube-apiserver |
 | etcd member 1  |<---->| etcd member 2  |<---->| etcd member 3  |
 +----------------+      +----------------+      +----------------+

External (etcd runs on dedicated hosts/pool)

 control-plane nodes: kube-apiserver ---> etcd member 1
                                  \-----> etcd member 2
                                  \-----> etcd member 3
```

- **Stacked etcd:** common with `kubeadm`; each control-plane node runs a static Pod `etcd` with data at a hostPath such as `/var/lib/etcd`. The manifest file is often at `/etc/kubernetes/manifests/etcd.yaml`; actual paths must be verified on the cluster.
- **External etcd:** the API server connects to a separately managed etcd cluster. Administrators must identify service units/Pods, endpoints, TLS, data directories, certificate locations, and startup methods on etcd hosts; do not assume kubeadm stacked manifests apply to external topologies.
- **Cloud-managed Kubernetes services:** many providers manage etcd; `etcdctl snapshot save` workflows on control plane hosts are usually unauthorized or inapplicable. This lesson is for **self-managed clusters with control over etcd**.

### 2.2. Quorum and the Scope of a Snapshot

etcd uses the Raft consensus protocol. To write data, the cluster must have a **majority of voting members** able to communicate. With 3 voting members, 2 are needed for quorum; with 5 members, 3 are needed. If quorum is lost, the API server typically cannot update state normally.

| Voting Members | Quorum | Members That Can Fail While Keeping Quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

A logical snapshot created via `etcdctl snapshot save` from **one healthy member** contains a copy of the consistent data known to that member. You do not need to stitch snapshots from all three members together to get the full dataset; members agree on the same logical keyspace. Even so, backup schedules should monitor leader status, replication health, and snapshot progress to avoid backing up from a failing or lagging member.

Distinguish two failure modes:

1. **One member is lost, but the cluster retains quorum:** usually repair the host or replace the member using `member remove`/`member add` and resync from healthy members, following etcd guides and platform plans. Do not restore an old snapshot onto a single member inside a running cluster.
2. **Complete data loss or inability to restore quorum reliably:** may require **disaster recovery** using a snapshot to bootstrap **a new logical etcd cluster**, coordinating the transition across all members, API server connections, and related data. This is a multi-step procedure that can lose changes made after the snapshot timestamp.

Do not treat snapshot restore as a fix-all for every etcd error. Disk full, inter-member networking issues, expired certificates, backend quota exhaustion, I/O latency, or losing a single host may have lower-risk fixes with less data loss.

## 3. Defining RPO, RTO, and Designing a Snapshot Policy

**RPO (Recovery Point Objective)** is the maximum acceptable loss of API state/data from rolling back to an older point; **RTO (Recovery Time Objective)** is the target time to restore service to an acceptable level. RPO drives snapshot frequency; RTO depends on incident detection, retrieving snapshots/keys, initializing etcd, API server, controllers, networking, and application verification.

Example: if required RPO is about 1 hour, taking nightly snapshots is insufficient. You might schedule every 30 minutes or every hour depending on runtime, missed-run risks, and policy, paired with verifying the copy **actually uploaded successfully to off-cluster storage**. Backup schedules are only part of RPO: a final snapshot that failed to upload or cannot be decrypted is still unusable.

| Design Question | Practical Decision to Record in Runbook |
| --- | --- |
| How recent must recovery points be? | RPO, snapshot schedule, alerting threshold on latest snapshot age |
| How quickly must applications recover? | RTO, drills with production-equivalent data and topology |
| What if the entire region/cluster is lost? | Store copies outside failure domain with independent access controls |
| What if snapshots are corrupted or altered/deleted by malware? | Multiple generations stored, immutable/versioning if supported, checksums, and restore drills |
| Who can read or restore? | Least privilege for backup/restore, separation of duties, access auditing |
| What sensitive data does the snapshot hold? | Encryption at rest/in transit, KMS/vault keys, lifecycle policy, and log restrictions |
| Is it enough to restore the whole app? | Separate backups of PKI/EncryptionConfiguration and PV/database data, version mapping |

An illustrative policy: snapshots **every 1 hour**, keep hourly copies for **48 hours**, daily copies for **14 days**, and weekly copies for **8 weeks**, replicated to a permission-isolated storage region or account, checksum-verified on every upload, and restore-drilled quarterly. This is **not a default standard**; adjust per RPO/RTO, storage demands, cost, and real testing duration. Do not keep all backups solely on the node/cluster at risk.

## 4. Preflight Before Snapshotting: Right Cluster, Endpoint, and Version

### 4.1. Finding etcd Endpoints and TLS

In common kubeadm stacked clusters, etcd members accept client connections over HTTPS port 2379 and peer replication on port 2380. Ports, addresses, and certificate paths may differ on other clusters. On an **authorized control-plane host** (not any machine with `kubectl`), verify the actual manifest/static Pod or service config:

```bash
# Example on a kubeadm stacked etcd control-plane host:
sudo grep -E -- '--(listen-client-urls|advertise-client-urls|data-dir|cert-file|trusted-ca-file)' \
  /etc/kubernetes/manifests/etcd.yaml

kubectl -n kube-system get pods -o wide
```

The `grep` command only reads **path/port flags**, without printing private key contents. If using external etcd, inspect the etcd service config on the corresponding hosts/pool and the API server's `--etcd-servers` endpoints. Do not expose etcd client ports to the Internet to run backups; prefer running on trusted hosts or over controlled management channels.

In kubeadm, a certificate set typically exists at:

- CA: `/etc/kubernetes/pki/etcd/ca.crt`;
- healthcheck client certificate: `/etc/kubernetes/pki/etcd/healthcheck-client.crt`;
- matching client key: `/etc/kubernetes/pki/etcd/healthcheck-client.key`.

These are **example paths for kubeadm**; verify actual files and appropriate permissions/Extended Key Usage. Do not copy keys into repositories, environment variables holding PEM contents, CI outputs, or tickets. File paths in commands do not expose key contents when executed properly; `set -x` logs or process monitoring tools can expose other arguments, so secrecy policies remain necessary.

### 4.2. Checking Member Health Before Backing Up

Example on a control-plane host with compatible `etcdctl` installed:

```bash
export ETCDCTL_API=3
export ETCD_ENDPOINT='https://127.0.0.1:2379'
export ETCD_CACERT='/etc/kubernetes/pki/etcd/ca.crt'
export ETCD_CERT='/etc/kubernetes/pki/etcd/healthcheck-client.crt'
export ETCD_KEY='/etc/kubernetes/pki/etcd/healthcheck-client.key'

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint health

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint status --write-out=table

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  member list --write-out=table
```

These variables contain only **file paths** and an endpoint, not private-key PEM data. If invoking from another container/host, adjust mounts/certificate paths; `127.0.0.1` only works if the CLI runs on the machine or network namespace listening on that port. `member list` requires appropriate operational permissions. Check `etcdctl version` and `etcdutl version`; the toolset should match the cluster's etcd version.

Passing `endpoint health` and `endpoint status` is a good sign, **not a guarantee** that the snapshot about to be created can be uploaded/restored. If the cluster lacks quorum, returns TLS errors, or has skewed/unstable members, assess health and recovery paths before proceeding; do not arbitrarily alter membership just to make a snapshot succeed.

## 5. Creating a Consistent Snapshot with `etcdctl snapshot save`

`etcdctl snapshot save` uses an etcd client endpoint to take a **consistent snapshot** without shutting down the cluster. Take snapshots from a healthy member; filenames should contain the UTC timestamp, cluster identifier, and traceability metadata, without sensitive data.

```bash
# Run in the same authorized privileged shell with permissions to read certs and write backups.
umask 077
install -d -m 0700 /var/backups/etcd

SNAPSHOT_FILE="/var/backups/etcd/etcd-$(date -u +%Y%m%dT%H%M%SZ).db"

etcdctl --endpoints="$ETCD_ENDPOINT" \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  snapshot save "$SNAPSHOT_FILE"
```

`ETCD_ENDPOINT`, `ETCD_CACERT`, `ETCD_CERT`, and `ETCD_KEY` are set as in section 4 **in the same privileged shell session**. If running under a dedicated backup account, grant proper cert-read/directory-write permissions per policy and adjust paths; do not mix two users causing env vars to vanish or snapshot writes to fail. Never use `chmod 777` to bypass permission errors.

`snapshot save` creates the file on **the host running the command**; it does not automatically copy it to off-cluster storage. Do not substitute direct copying of `/var/lib/etcd/member/snap/db` while etcd is running: a raw copy can miss the latest WAL data, and integrity/restore metadata differs from API snapshots. Copying the live data directory directly can easily yield an inconsistent copy without proper filesystem snapshot mechanisms.

### 5.1. Verifying the Newly Created Snapshot

```bash
etcdutl snapshot status "$SNAPSHOT_FILE" --write-out=table
sha256sum "$SNAPSHOT_FILE" > "$SNAPSHOT_FILE.sha256"
sha256sum --check "$SNAPSHOT_FILE.sha256"
ls -lh "$SNAPSHOT_FILE" "$SNAPSHOT_FILE.sha256"
```

`etcdutl snapshot status` displays metadata such as hash/revision, key count, and total size when supported; do not use `revision` as the exact snapshot time. `sha256sum` creates a checksum **to detect file modification** during transit/storage. Checksums alone do not prove the snapshot contains business-valid data, and a checksum stored alongside the file can be modified simultaneously by an attacker; protect metadata/checksums in a trusted system and **test restores**.

Depending on the version, `etcdutl snapshot status` is preferred over the older `etcdctl snapshot status`. Upon success, record non-sensitive metadata (UTC timestamp, cluster, etcd version, size, checksum, copy path, check results). Do not print `etcdctl get / --prefix` to "inspect backup contents": etcd may contain Secrets, tokens, and sensitive data.

### 5.2. Transferring Snapshots to Standby Storage

After snapshot and checksum pass, upload **both the backup file and metadata/checksum** to a backup repository isolated from the cluster's failure domain. Use TLS in transit and encryption at rest managed by the organization (KMS/envelope encryption or encrypted storage). Define who can upload, read, delete, and restore. Separate delete permissions from writer permissions if supported; use immutability/object lock and versioning aligned with retention.

Suggested workflow for a scheduled job:

```text
UTC schedule trigger
    |
    v
Check TLS/endpoint/quorum -> snapshot save
    |
    v
Check command, size, status, checksum
    |
    v
Encrypted upload + metadata to off-cluster repository
    |
    v
Verify uploaded copy (checksum/readback)
    |
    v
Mark backup successful + emit metrics/alerts
    |
    v
Apply retention via approved mechanism
```

Do not mark a backup successful just because `snapshot save` exited 0 if the upload failed. Monitor **age of the last recoverable backup**, creation/upload duration, permission errors, destination storage capacity, and passing restore drills. If no snapshot appears within the RPO threshold, alert operations.

## 6. Protecting Snapshots as Sensitive Assets

An etcd snapshot can expose Secrets, credentials, or infrastructure details from the capture time, even if those values were later rotated on the cluster. Manage per these principles:

1. **Least privilege:** the backup account only has required access to the etcd endpoint, working directory, and backup store. Only authorized recovery teams may download/decrypt sensitive snapshots. Avoid spreading admin client certs.
2. **Encryption:** protect both in transit and at rest; storage and decryption keys should have clear permission boundaries. Encrypting Secrets at the API server does not replace encrypting **the entire snapshot**, as snapshots hold many object types and metadata.
3. **Failure domain separation:** keep at least one copy off-host, off-cluster, and outside shared-failure regions per recovery requirements; avoid relying solely on PVCs inside the cluster being rescued.
4. **Integrity:** store checksums and verify after upload; prevent unauthorized overwrite/modification; test restores in isolated environments.
5. **Lifecycle:** enforce retention, delete permissions, and proper data destruction procedures. Never auto-delete the last good backup before a new one is verified.
6. **Audit:** log timestamps, actors, purposes, and read/restore outcomes; never log snapshot contents or private keys. Consider rotating credentials if unauthorized access is suspected.
7. **Key dependencies:** separately back up required certs/kubeconfigs, `EncryptionConfiguration` details, and keys still used to decrypt API data; key storage procedures must be independent of the protected data repository.

In demo environments, commands can be tested on dummy data. **Never take production snapshots onto personal laptops or unapproved lab clusters**, as doing so can expose real data even without intending to read Secrets.

## 7. Restoring: Choose the Right Scenario Before Acting

Snapshot restore is a **cluster-wide state-changing operation**. Before starting, halt unnecessary config changes, communicate incident scope, confirm which data will be lost by rolling back to the snapshot timestamp, safely preserve existing copies, and plan for systems outside etcd. If one member is lost while quorum remains active, review member repair/rejoin in section 2; do not reflexively restore the entire cluster.

### 7.1. Why Does Restore Create a New Logical Cluster?

`etcdutl snapshot restore` recreates the data directory and membership metadata to initialize a **new logical etcd cluster** from the snapshot. For multi-member clusters, restore the **same snapshot** on each target member with its own name and peer URL, while using the **same initial cluster declaration and token** so members recognize each other. Never let surviving old members mix with the new cluster; membership/cluster IDs will be incompatible and the risk of corrupting writes is very high.

If the snapshot is older than pre-incident state, Kubernetes API revisions roll back. Informers/controllers may hold caches and higher `resourceVersion`s than the snapshot. Etcd-supported restore options like `--bump-revision` combined with `--mark-compacted` are recommended in Kubernetes contexts to advance revisions and force watchers to refresh caches rather than trusting stale state. **The bump value must account for update rates and maximum downtime**, and flags must be verified against the exact `etcdutl` version in use. This does not recover objects changed after the snapshot; those changes can still be lost.

### 7.2. Three-Member Recovery Example in an Isolated Drill Environment

Suppose a verified snapshot sits at `/secure/restore/etcd-good.db` and a drill cluster has three members:

| Member | Example Peer URL | Post-Restore Data Directory on Host |
| --- | --- | --- |
| `cp-1` | `https://10.0.0.11:2380` | `/var/lib/etcd-restored` on host 1 |
| `cp-2` | `https://10.0.0.12:2380` | `/var/lib/etcd-restored` on host 2 |
| `cp-3` | `https://10.0.0.13:2380` | `/var/lib/etcd-restored` on host 3 |

IP addresses and names in the example are **illustrative only** and must not be used verbatim in production. On each host, install a compatible `etcdutl`, place the verified snapshot securely, and ensure **no etcd process is currently using the target data directory**.

Example restore **on host `cp-1`** after isolating the old cluster and stopping etcd in the drill environment:

```bash
etcdutl snapshot restore /secure/restore/etcd-good.db \
  --name=cp-1 \
  --initial-cluster='cp-1=https://10.0.0.11:2380,cp-2=https://10.0.0.12:2380,cp-3=https://10.0.0.13:2380' \
  --initial-advertise-peer-urls='https://10.0.0.11:2380' \
  --initial-cluster-token='restore-drill-001' \
  --data-dir='/var/lib/etcd-restored' \
  --bump-revision=1000000000 \
  --mark-compacted
```

On hosts `cp-2` and `cp-3`, repeat with the **same snapshot, same `--initial-cluster`, same `--initial-cluster-token`, and bump value**; change `--name` and `--initial-advertise-peer-urls` for each member. `--data-dir` is a path on **the host running the command**, so identical strings across hosts do not mean writing to a shared disk. Never mix data restored from snapshots taken at different times.

**Note on `--bump-revision`:** `1000000000` is a common illustrative value demonstrating how to prevent watch revision rollback, **not a universal constant**. Verify supported etcdutl versions and pick a threshold matching API write rates, snapshot age, and outage duration. `--mark-compacted` forces watchers to relist; this reduces the risk of controllers holding stale caches. When restoring a non-Kubernetes cluster, bumping/compaction decisions may differ.

### 7.3. Adjusting etcd and API Server Startup

Restore creates data directories; it **does not automatically restart static Pods or services**. In kubeadm stacked setups, kubelet watches `/etc/kubernetes/manifests/etcd.yaml`; to stop etcd safely during restore, **temporarily move the manifest out of the kubelet-watched directory** per the platform runbook and confirm the old process stopped. Merely renaming the file **inside the manifests directory** can still cause kubelet to pick it up as a static Pod, as kubelet scans files by content rather than file extension alone. Keep the old manifest/host data dir for analysis or rollback per procedure; do not delete them directly before confirming the snapshot works.

In a kubeadm static Pod, the etcd command typically sets `--data-dir=/var/lib/etcd` **inside the container** and mounts a hostPath from the host. If restoring to `/var/lib/etcd-restored` on the host, update the **hostPath of the etcd-data volume** to point to the restored directory, while the path inside the container can remain `/var/lib/etcd`. Simultaneously match `--name`, peer URLs, `--initial-cluster`, `--initial-cluster-token`, certificate SANs, and all listener/advertise settings with the rebuilt cluster. Do not update just one flag and assume configs are synchronized.

With external etcd, update process/systemd/static pod configurations on each host and verify the API server connects to the right new endpoints via `--etcd-servers`, TLS CA, and client certificates. The startup sequence must ensure **the new etcd cluster reaches quorum before expecting the API server to operate stably**. For HA control planes, coordinate load balancers, certificate details, and actual endpoint addresses.

The guidance above is a **drill pattern for understanding mechanics**; production runbooks must specify exact stop/start steps for each process, data paths, snapshot sources, peer URL mappings, file permissions, and stop criteria for the specific architecture. Mishandling a running etcd or a data directory holding real data can destroy cluster state.

## 8. Post-Restore Checks: Beyond Checking Whether etcd Has a Leader

After starting the restored cluster, use appropriate client certificates to inspect **all members**, leader status, and API data. Example when tooling allows connecting to multiple endpoints:

```bash
etcdctl \
  --endpoints='https://10.0.0.11:2379,https://10.0.0.12:2379,https://10.0.0.13:2379' \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint health

etcdctl \
  --endpoints='https://10.0.0.11:2379,https://10.0.0.12:2379,https://10.0.0.13:2379' \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  endpoint status --write-out=table

etcdctl \
  --endpoints='https://10.0.0.11:2379' \
  --cacert="$ETCD_CACERT" --cert="$ETCD_CERT" --key="$ETCD_KEY" \
  member list --write-out=table
```

IPs, TLS variables, and CAs here must match **the recovered drill cluster**; do not reuse credentials in unauthorized environments. `endpoint health` does not prove Kubernetes state is consistent with external systems; also verify:

```bash
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get namespaces
kubectl get deployments -A
kubectl get pods -A -o wide
kubectl get pvc -A
kubectl get events -A --sort-by=.lastTimestamp
```

If the API server is not ready yet, inspect TLS/etcd connection logs, encryption provider config, certificates, and static Pod status before blaming workloads. Once the API is ready, check controller-manager, scheduler, DNS, CNI/CSI, ingress, Services/EndpointSlices, HPA, RBAC, and all critical workloads. Check Deployment `availableReplicas` and test application requests, not just `Running` Pod counts.

Special issues after rolling back to an older snapshot:

- **API resources may reappear or vanish:** a deleted/rotated Secret, a revoked RoleBinding, or a Deployment created after the snapshot may differ from current reality. Evaluate security impact and sync in a controlled manner from GitOps/source of truth.
- **External storage does not roll back to the same timestamp:** PVs/PVCs, real volumes, cloud disks, and databases may differ from restored metadata. Inventory gaps, inspect owners/finalizers, and restore data using storage/application-specific tools.
- **Client cache/watch:** informers need to relist; watch for `resourceVersion` errors, watch compaction, controller reconciliation, and operators before reopening all change flows.
- **Credentials and certificates:** verify EncryptionConfiguration can still decrypt Secrets in the snapshot; consider rotating credentials/ServiceAccount tokens per policy if the old snapshot resurrects invalidated values.
- **New quorum and topology:** `member list` must show accurate membership; prevent old-cluster members from rejoining when nodes recover or processes start unexpectedly.

Once the system stabilizes and is verified, take a **new snapshot from the recovered cluster**, confirm uploads to backup storage, and update incident documentation. Do not rush to delete old snapshots or investigative state before completing the postmortem.

## 9. Minimal Drillable Runbook

| Phase | Actions | Gate to Advance |
| --- | --- | --- |
| Preparation | Map stacked/external topology, member IDs, peer URLs, host data paths, CA/client certs, encryption keys, RPO/RTO | Owner assigned and backup configs/keys held in a trusted location |
| Cluster check | `endpoint health`, `endpoint status`, `member list`; verify quorum and disk | Snapshot taken from a healthy member with file write capability |
| Capture snapshot | `etcdctl snapshot save` against a chosen endpoint | Exit code 0, non-empty file |
| Verify & protect | `etcdutl snapshot status`, checksum, encrypted upload, readback | Verified off-cluster copy with full traceability metadata |
| Restore drill | Isolate environment; stop old etcd, restore with new membership, start and achieve quorum | All new members healthy, zero collision with production cluster |
| Kubernetes check | API server readiness, controllers, resources, Secrets, storage mapping, networking, workload SLOs | Application actually serves and RTO target measured |
| Closure | Document results, update runbook, test backup alerts, re-snapshot new cluster if real DR | Actual RPO/RTO report and list of remaining gaps |

Production runbooks need explicit **stop criteria**: discovering wrong cluster/context; missing checksum or un-decryptable snapshot; actual quorum healthy and single-member repair not yet evaluated; active process using target data directory; mismatched peer URLs/PKI; no recovery plan for business storage; or inability to identify the data loss window. When hitting those conditions, halt destructive steps, preserve evidence, and re-evaluate rather than forcing a restore.

## 10. Practical Scenarios and Reasoning

### 10.1. Snapshot File Exists, but Off-Cluster Repository Is Empty

A job ran `snapshot save` successfully on a control-plane node, but object storage upload failed due to expired credentials. If the node and its local disk are lost, there is no recovery copy. **Conclusion:** measure backup success at **readback verification from standby storage**; alert on the age of the last usable copy, not just `etcdctl`'s exit code.

### 10.2. Losing One Member in a Three-Member Cluster

Three members were healthy, one host dies, yet the remaining two still serve. Quorum remains intact (2/3). Diagnose host/network/storage, check `member list`, and follow the member remove/re-add procedure documented for your etcd version and bootstrap tool; avoid restoring an old snapshot that rolls the entire cluster back into the past. Consider full-cluster restore only when desired state cannot be reliably recovered while keeping quorum.

### 10.3. etcd Recovers Successfully, but Some Secrets Are Unreadable

The snapshot was taken when the API server used encryption key `K1`; the recovery environment only has the new `K2` config/key. etcd is healthy because it does not decrypt app-level Secrets, yet the API server fails decrypting objects encrypted with K1. **Conclusion:** back up and test recovery of **encryption configs/keys outside etcd**, managing key lifecycles until data using old keys is safely migrated.

### 10.4. Post-Restore Controllers Behave Abnormally or Workloads Revert

The snapshot has a lower revision than before the incident, while clients/operators cached newer state; objects created or deleted after the snapshot may also differ. Check whether restore used appropriate flags to bump revision and mark compacted, whether controllers relisted, and then reconcile against GitOps/source of truth and external data side effects. Do not blindly `apply` all old manifests or ignore resource conflicts before assessing diffs.

### 10.5. Snapshot Restores Cleanly, but the Database Does Not Recover

etcd holds StatefulSet and PVC metadata, while database contents reside on a separate PV. Pods may stay `Pending` because the volume fails to attach or run with time-skewed data. Database backups/PITR and proper application data recovery are required; etcd snapshots only restore **Kubernetes management state**.

## 11. Practice Questions and Completion Criteria

1. A three-member etcd cluster loses one host, yet `endpoint health` on the remaining two members succeeds. Would you choose full-cluster snapshot restore or membership repair? Explain the impact on quorum and RPO.
2. An organization requires at most a 30-minute RPO, but snapshots run hourly and upload to another site 20 minutes later. How should scheduling and monitoring change to meet RPO in the worst case?
3. Why does a passing `sha256sum` not suffice to conclude a snapshot will recover Kubernetes? Name at least four things to verify in a restore drill.
4. For kubeadm stacked etcd, distinguish hostPath `/var/lib/etcd-restored` from `--data-dir=/var/lib/etcd` inside the container. What happens if you restore into the new directory while the static Pod still mounts the old one?
5. After restoring etcd, PV/PVC objects exist, yet the StatefulSet Pod cannot mount the volume. Which layers outside etcd need restoration or reconciliation?
6. Why might retaining `EncryptionConfiguration` and old keys be necessary even when snapshot restore succeeded and etcd has a leader?
7. If a client/controller already observed a `resourceVersion` higher than the snapshot, what problem do `--bump-revision` and `--mark-compacted` address? Do they recreate data written after the snapshot?

### References

- [Kubernetes: Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/) — context on administering etcd with Kubernetes.
- [etcd: Disaster recovery](https://etcd.io/docs/v3.5/op-guide/recovery/) — snapshot restore, member config, and revision bumping.
- [etcd: Maintenance](https://etcd.io/docs/v3.5/op-guide/maintenance/) — checks, maintenance, and notes on etcd data.
- [Kubernetes: Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — role of encryption configs/keys outside etcd.

**Completion criteria:** the operations team holds consistently created etcd snapshots with checksums stored encrypted off-cluster, knows real RPO/RTO from drills, possesses essential recovery keys/configs, and verifies both control plane and applications post-restore. A `.db` file sitting on disk is merely **backup command output**; recovery capability is proven by **secure off-cluster copies and successful restore drills**.
