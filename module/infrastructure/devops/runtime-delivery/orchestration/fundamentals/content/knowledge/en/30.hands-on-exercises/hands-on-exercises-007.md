# Verifying Data Persistence After Workload Replacement

In Kubernetes, a Pod is an execution unit with a relatively short lifecycle. When a node fails, a Deployment rolls out a new version, or an operator deletes a Pod to resolve an issue, the controller can create another Pod to maintain desired state. A new Pod has its own filesystem, so data written only to a container's filesystem or a Pod-scoped volume can be lost when the old Pod is replaced.

This hands-on exercise helps learners verify how to persist data across Pod lifecycles using a PersistentVolumeClaim (PVC). We deploy a single-replica Deployment, attach a PVC to a data directory, write a verification file, delete the existing Pod, and wait for the Deployment to create a new Pod. Afterward, we read the file back from the new Pod and confirm the data remains intact on the same claim.

This exercise falls within cluster workload orchestration: the controller maintains the desired replica count, Pods are recreated per declarative state, and the storage layer provides a data lifecycle independent of the Pod lifecycle. The outcome to demonstrate is that data stored on a volume provisioned through a PVC remains readable after Pod replacement.

## Exercise Objectives

Upon completing this exercise, learners will be able to:

- Distinguish a container's filesystem, an ephemeral Pod-scoped volume, and persistent volumes requested via a PVC.
- Create a PVC and attach the claim to a Pod managed by a Deployment.
- Write verification data to the volume, delete the Pod, and wait for the controller to create a replacement Pod.
- Confirm the new Pod has a different UID yet can still read the previously written data.
- Inspect PVC/PV status and diagnose situations where a claim is unbound or a volume cannot be mounted.
- Explain testing limitations: a PVC decouples data lifecycle from Pods, but does not by itself replace backups or disaster recovery policies.

## 1. Context and Model Under Test

### 1.1. Why Can Data Be Lost When a Pod Is Recreated?

Each container has its own writable layer. If an application writes files to a directory not mounted from an external volume, that data belongs to the container and should not be treated as durable storage.

Kubernetes also provides several volume types with different lifecycles:

| Storage Method | Lifecycle Scope | Outcome When Pod Is Deleted and Recreated |
|---|---|---|
| Container writable layer | Container | Data is not guaranteed to survive |
| emptyDir | Pod | Directory is recreated with the new Pod; old data is lost |
| PersistentVolume via PVC | Managed independently of Pods | Data can be reattached to the new Pod, depending on backend and storage policy |

One distinction to note: if a container merely restarts inside the same Pod, an `emptyDir` volume still belongs to that Pod and usually remains intact. This exercise deletes the Pod itself to test the lifecycle boundary between Pods and persistent storage.

### 1.2. How Do PVC, PV, and StorageClass Relate?

- **PersistentVolume (PV)** represents a piece of storage resource managed by the cluster. PVs can be pre-provisioned or dynamically provisioned via a storage provisioner.
- **PersistentVolumeClaim (PVC)** is a workload's request for storage, specifying capacity and access modes. Pods reference a PVC by claim name.
- **StorageClass** describes how the cluster provisions a class of storage. When a PVC omits a StorageClass, Kubernetes typically uses the default StorageClass if the cluster has one configured.
- **Volume mount** attaches the volume referenced by the PVC to a path inside the container.

A PVC is a separate object from Pods and Deployments. Deleting a Pod or Deployment does not automatically delete the PVC. When a new Pod references the same PVC, Kubernetes can reattach the corresponding volume to that Pod.

### 1.3. Verification Flow

~~~mermaid
flowchart TD
    A["Create PVC persistence-data"] --> B["StorageClass provisions PV"]
    B --> C["Deployment creates Pod"]
    C --> D["Pod mounts PVC at /data"]
    D --> E["Write proof.txt to /data"]
    E --> F["Delete current Pod"]
    F --> G["Deployment creates replacement Pod"]
    G --> H["New Pod mounts same PVC"]
    H --> I["Read proof.txt back"]
    I --> J{"Content intact?"}
    J -->|Yes| K["Confirm data persists across Pod replacement"]
    J -->|No| L["Inspect claim, volume mount, and events"]
~~~

In this exercise, the Deployment has only one replica to clearly observe the Pod replacement process. The `Recreate` strategy prevents two Pods of the same Deployment from overlapping during rollout. We delete the Pod using `kubectl`; the Deployment controller automatically creates a replacement Pod to maintain `replicas: 1`.

## 2. Environment Preparation

You need:

- A working Kubernetes cluster with `kubectl` pointed at the right context.
- Permissions to create Namespaces, Deployments, Pods, and PersistentVolumeClaims in the cluster.
- A default StorageClass with an active provisioner, or knowledge of the StorageClass name to use.
- A dedicated namespace for the lab. Do not use production data or volumes holding data that must be protected.

Verify context and StorageClasses:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get storageclass
~~~

If the last command does not show a default StorageClass, ask your cluster administrator for the appropriate StorageClass name and explicitly set `storageClassName` in the PVC in the next section. Do not proceed before confirming how volume provisioning works.

## 3. Creating the PVC and Deployment

Create a file named `persistence-lab.yaml` with the following contents. The manifest includes a dedicated namespace, a PVC requesting 1 GiB, and a single-Pod Deployment mounting the claim at `/data`.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: persistence-lab
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: persistence-data
  namespace: persistence-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  # If the cluster has no default StorageClass, specify:
  # storageClassName: <storage-class-name>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: persistence-check
  namespace: persistence-lab
  labels:
    app: persistence-check
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: persistence-check
  template:
    metadata:
      labels:
        app: persistence-check
    spec:
      containers:
        - name: writer
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - while true; do sleep 3600; done
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: persistence-data
~~~

In the manifest:

- The PVC requests 1 GiB of capacity with `ReadWriteOnce` access mode.
- The Deployment maintains one replica. The BusyBox container runs in the background so we can run commands to write and read files.
- The volume named `data` references the `persistence-data` claim and is mounted at `/data`.
- `storageClassName` is left unset so Kubernetes selects the default StorageClass. If the cluster requires a specific StorageClass, fill in the name provided by your administrator.

`ReadWriteOnce` allows the volume to be mounted read-write by a single node at a time. This is not an absolute rule that only one Pod can access the volume: multiple Pods on the same node may share it depending on implementation and driver. This lab uses one replica to avoid introducing concurrent access variables.

Apply the manifest:

~~~bash
kubectl apply -f persistence-lab.yaml
~~~

Check the PVC:

~~~bash
kubectl get pvc -n persistence-lab
kubectl describe pvc persistence-data -n persistence-lab
~~~

The PVC normally transitions to `Bound` once the provisioner allocates a PV. With a StorageClass using `volumeBindingMode: WaitForFirstConsumer`, the PVC may stay `Pending` until a Pod using it is scheduled. After applying the manifest, watch both the PVC and Pod; confirm the PVC is `Bound` once scheduling and provisioning complete. If both PVC and Pod remain waiting, consult the troubleshooting section at the end.

Wait for the Deployment to have a ready Pod:

~~~bash
kubectl rollout status deployment/persistence-check -n persistence-lab --timeout=120s
kubectl get pods -n persistence-lab -l app=persistence-check -o wide
~~~

Expected result: one Pod is Running and Ready. PVC `persistence-data` is bound or provisioned according to the StorageClass mode. Inspect the claim referenced by the Pod:

~~~bash
kubectl describe pod -n persistence-lab -l app=persistence-check
~~~

Under `Volumes`, confirm volume `data` references claim `persistence-data`. Under `Mounts`, confirm container `writer` has the `/data` path.

## 4. Writing Verification Data

Write two files to the volume: one containing an identifier string and one containing the creation timestamp. The `exec` command targets the Deployment so `kubectl` picks the current Pod.

~~~bash
kubectl exec -n persistence-lab deployment/persistence-check -- sh -c 'printf "persist-check-2026-01\n" > /data/proof.txt; date -u > /data/created-at.txt'
~~~

Read them back immediately inside the current Pod:

~~~bash
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/proof.txt
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/created-at.txt
~~~

Expected output of the first command:

~~~text
persist-check-2026-01
~~~

If writing fails, check volume mounts, permissions, and Pod status before continuing. Do not delete the Pod before confirming the data was written successfully.

Save the current Pod details to compare after replacement:

~~~bash
kubectl get pods -n persistence-lab -l app=persistence-check -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,STATUS:.status.phase
~~~

Record the Pod name and UID. The UID uniquely identifies a specific Pod object; a newly created Pod will have a different UID even when the workload name and labels stay the same.

## 5. Deleting the Pod and Verifying the Replacement Pod

Delete the current Pod by label:

~~~bash
kubectl delete pod -n persistence-lab -l app=persistence-check
~~~

This command deletes only the Pod matching the label. The Deployment controller still exists and will create a new Pod to satisfy desired state `replicas: 1`.

Wait for the new Pod to be Ready:

~~~bash
kubectl wait --for=condition=Ready pod -l app=persistence-check -n persistence-lab --timeout=120s
kubectl get pods -n persistence-lab -l app=persistence-check -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,STATUS:.status.phase
~~~

Compare with the details recorded in the previous step. The new Pod must have a different UID. If the Pod is not Ready after the timeout, check events and volume status before continuing.

Read the files back from the new Pod:

~~~bash
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/proof.txt
kubectl exec -n persistence-lab deployment/persistence-check -- cat /data/created-at.txt
~~~

**Expected result:** `proof.txt` still contains `persist-check-2026-01` and the timestamp in `created-at.txt` matches the time written before deleting the Pod. This proves the new Pod remounted the volume referenced by the same PVC and the verification data survived.

Inspect the PVC after Pod replacement:

~~~bash
kubectl get pvc persistence-data -n persistence-lab
kubectl describe pvc persistence-data -n persistence-lab
~~~

The PVC must still exist as `persistence-data` in `Bound` state. To inspect which PV the claim uses, take the `VOLUME` value from `get pvc` and inspect the corresponding PV:

~~~bash
kubectl get pv <pv-name>
kubectl describe pv <pv-name>
~~~

Do not create a new PVC for the replacement Pod. Creating a new claim can cause the cluster to provision a different volume, and old data will not appear in that new volume.

## 6. Analyzing the Results

The exercise succeeds when all of the following conditions are observed simultaneously:

| Evidence | Before Deleting Pod | After Pod Replacement |
|---|---|---|
| Deployment | Has one desired replica | Still maintains one replica |
| Pod UID | Initial UID | New UID different from initial UID |
| PVC | `persistence-data` exists | Same `persistence-data` PVC still exists |
| Volume mount | Claim mounted at `/data` | New Pod remounts same claim at `/data` |
| `proof.txt` | Contains verification content | Content unchanged |
| `created-at.txt` | Contains initial creation timestamp | Retains initial timestamp |

Controllers are responsible for maintaining workload state: when a Pod is deleted, the Deployment and ReplicaSet detect actual Pods are fewer than desired replicas and create a replacement Pod. The PVC provides a storage reference so the new Pod can reuse the data. These two mechanisms coordinate while having independent lifecycles.

If data were written only to the container filesystem, a new Pod would have no reason to see the old data. If `emptyDir` were mounted, data would survive container restarts within the same Pod but be lost when the Pod is deleted. With a PVC, data lives on a volume whose lifecycle is independent of Pods, allowing it to be remounted after workload recreation.

## 7. Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| PVC in `Pending` state | No default StorageClass, wrong StorageClass name, inactive provisioner, or unsupported capacity/access mode | Run `kubectl get storageclass` and `kubectl describe pvc`; verify class name and provisioning events |
| Pod in `Pending` state | Volume not yet provisioned, node does not meet requirements, or volume waiting to attach | Run `kubectl describe pod` and read Events; check PVC/PV and node resources |
| Pod stuck in `ContainerCreating` | CSI driver or storage backend error during mount/attach | Check Pod Events and storage component status per your permissions |
| Write command returns `Permission denied` | Ownership or directory permissions mismatch with container user | Check `securityContext`, volume permissions, and storage backend policies |
| New Pod Running but `proof.txt` not found | Pod did not mount the right claim, wrong `mountPath`, or workload references a different PVC | Inspect `volumes`, `volumeMounts`, `claimName`, and Pod description |
| PVC replaced by another claim | Manifest or manual action created a new PVC | Compare claim names, `volumeName` field, and bound PV |
| New Pod not created | Deployment deleted, replicas set to 0, or selector mismatch | Inspect Deployment, ReplicaSet, and Pod labels via `kubectl get/describe` |
| Volume cannot attach to new node | Backend or access mode restricts attachment location; volume still detaching from old node | Check attach/mount events, topology, and storage provisioner documentation |

Diagnostic commands:

~~~bash
kubectl get deployment,replicaset,pod -n persistence-lab
kubectl get pvc -n persistence-lab
kubectl get pv
kubectl get events -n persistence-lab --sort-by=.lastTimestamp
kubectl describe deployment persistence-check -n persistence-lab
kubectl describe pvc persistence-data -n persistence-lab
~~~

If the PVC is Bound yet the Pod cannot mount the volume, do not immediately delete the claim or create a new one. First read events to determine whether the error lies in the scheduler, attach, mount, permissions, or storage backend. Creating a new claim can cause the workload to use an empty volume and make locating old data harder.

## 8. Extension Experiments

### 8.1. Comparing with emptyDir

You can repeat the lab in another namespace by changing the volume source in the Pod template to:

~~~yaml
volumes:
  - name: data
    emptyDir: {}
~~~

Keep the `volumeMount` at `/data`. Write `proof.txt`, delete the Pod, and wait for the Deployment to create a new Pod. This time, the verification file will be gone because `emptyDir` is recreated alongside the new Pod.

When experimenting, use a separate namespace or delete the old workload after recording results. Never directly alter the volume source in an environment holding data you need to keep.

### 8.2. Deleting the Deployment While Keeping the PVC

Another test is to delete the Deployment, keep the PVC intact, and then recreate the Deployment referencing the exact same `persistence-data` claim. Once the new Pod is Ready, read `proof.txt` again. Data can still remain because deleting a Deployment does not delete the PVC.

To try this experiment, back up your manifest before editing and confirm the claim still exists:

~~~bash
kubectl delete deployment persistence-check -n persistence-lab
kubectl get pvc persistence-data -n persistence-lab
~~~

Then reapply the manifest to recreate the Deployment and inspect the file contents. Do not delete the PVC during this step.

### 8.3. Understanding Access Modes and Data Sharing

Review common access modes:

- `ReadWriteOnce` (RWO): volume can be mounted read-write by one node at a time.
- `ReadOnlyMany` (ROX): volume can be mounted read-only by multiple nodes if supported by the backend.
- `ReadWriteMany` (RWX): volume can be mounted read-write by multiple nodes if supported by the backend.
- `ReadWriteOncePod` (RWOP): restricts volume to read-write mount by a single Pod cluster-wide when supported by the CSI driver.

Access modes describe mounting capabilities provided by the storage backend; they do not automatically solve data synchronization when multiple processes write concurrently. Applications still require appropriate locking, transactions, or coordination protocols if multiple replicas access shared data.

## 9. Limitations of Results and Cleanup

The lab results demonstrate that data on a volume referenced by a PVC can survive Pod replacement on the current cluster. They do not prove the volume can withstand every kind of failure.

Actual durability depends on the storage provisioner, backend, topology, reclaim policy, snapshot policies, and backups. A PVC does not automatically create backups. A volume can survive Pod replacement yet still lose data if the backend fails, an operator deletes the claim, a reclaim policy deletes the PV, or the application writes inconsistent data.

Before cleaning up, verify that the data in the namespace is strictly test data. Deleting the namespace deletes the PVC; whether the underlying volume is retained or deleted afterward depends on the reclaim policy and storage provisioner. For reused environments, keep the claim and delete it only when confirmed the data is no longer needed.

If this is a disposable lab cluster and results have been saved, you can clean up the namespace:

~~~bash
kubectl delete namespace persistence-lab
~~~

If you want explicit control over data deletion, inspect the PV and reclaim policy before deleting the PVC:

~~~bash
kubectl get pvc persistence-data -n persistence-lab
kubectl get pv <pv-name> -o yaml
~~~

Delete the claim only once you accept the consequences under the PV's reclaim policy and cluster storage policies.

## Completion Checklist

- [ ] Cluster has a suitable StorageClass/provisioner and the PVC is provisioned.
- [ ] Deployment has one replica and Pod mounts `persistence-data` at `/data`.
- [ ] `proof.txt` and `created-at.txt` were written to the volume.
- [ ] Pod UID was recorded prior to deletion.
- [ ] Pod was deleted and Deployment created a replacement Pod in Ready state.
- [ ] New Pod UID differs from the old UID.
- [ ] PVC remains `persistence-data` and is referenced by the new Pod.
- [ ] Contents of `proof.txt` and `created-at.txt` remain intact after Pod replacement.
- [ ] You can explain the difference between `emptyDir` and a PVC, as well as limitations regarding backups and storage backend durability.

Upon completion, learners have direct evidence that controllers can replace Pods to maintain workloads while PVCs allow new Pods to continue using data saved on persistent volumes.
