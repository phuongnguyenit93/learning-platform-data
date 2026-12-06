# Observing Replacement Replica Creation When Processes or Nodes Fail

## Exercise Objectives

A container orchestration platform must maintain desired state when processes, containers, Pods, or nodes encounter failures. However, each failure layer triggers a different recovery mechanism. Without distinguishing these mechanisms, an operator might see a Pod running again and conclude the system has healed, while ready replica counts remain short or the application has lost data.

This hands-on exercise uses a two-replica sample application to observe four scenarios:

1. A container process exits or is judged unhealthy by a liveness probe.
2. A readiness probe fails while the process remains running.
3. A Pod is deleted and the Deployment creates a replacement Pod.
4. A worker node loses connectivity and workloads are rescheduled onto healthy nodes.

All operations use a dedicated namespace. The real node-loss simulation uses a separately created multi-worker Kind cluster so shared clusters are not affected.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners connect the concepts of desired state, Deployment, ReplicaSet, kubelet, scheduler, probes, eviction, node conditions, and volume lifecycle with evidence observed via `kubectl`.

Upon completion, learners can answer: which component detects the failure, which restarts the container, which creates a new Pod, where the new Pod is placed, when the service returns to full replica capacity, and which data may require separate recovery.

## Distinguishing Self-Healing Layers

Kubernetes involves multiple cooperating mechanisms, not all of which create a new Pod.

| Scenario | Detection/Handling Mechanism | What Usually Changes | Pod UID |
| --- | --- | --- | --- |
| Container process exits | kubelet applies restartPolicy | Container is restarted inside the existing Pod | Unchanged |
| Repeated liveness probe failures | kubelet terminates and restarts the container | Restart count increments; Pod continues to exist | Unchanged |
| Readiness probe fails | kubelet marks container/Pod unready | Pod is removed from traffic-serving endpoints | Unchanged |
| Pod deleted or evicted | ReplicaSet/Deployment or corresponding controller reconciles desired state | Creates a replacement Pod | Changes |
| Node loses connectivity | Node controller updates condition/taint; eviction and workload controllers handle | Pods on the node may be deleted after timeout; controller creates replacements | Changes |
| Job Pod fails | Job controller applies backoffLimit and retry policy | May create a new Pod for the next attempt | Changes |
| StatefulSet Pod recreated | StatefulSet controller maintains ordinal and identity | New Pod may reuse the old ordinal's name and PVC | Changes |

### Container Restart and Pod Replacement Are Two Different Things

When the main process in a container exits, kubelet can restart the container according to `restartPolicy`. In a Deployment, a Pod's `restartPolicy` is fixed to `Always`. The new container runs inside the same Pod, so the Pod name and UID usually remain unchanged; `restartCount` increases.

When a Pod is deleted, the Deployment does not restart the old container. The ReplicaSet sees fewer Pods than desired replicas and creates a new Pod. The new Pod has a different UID, may be placed on a different node, and starts with a fresh container writable filesystem layer.

This also means logs from a previous container and logs from an old Pod have different scopes. `kubectl logs --previous` can read the prior container run within the same Pod if the logs still exist. It is not a mechanism for querying logs of a deleted Pod; that requires centralized logging.

### Readiness, Liveness, and Startup Probes

- **Readiness probe** indicates whether the container can accept traffic. When readiness fails, the Pod's endpoint is no longer considered ready; the container is not restarted solely because of a readiness failure.
- **Liveness probe** determines whether the process needs to be restarted. Once the probe fails enough consecutive times, kubelet terminates the container and restarts it per `restartPolicy`.
- **Startup probe** protects slow-starting applications. While the startup probe has not succeeded, kubelet does not run liveness and readiness probes in the normal manner.

Probes should measure states from which the application can recover. If a liveness probe depends on an external database, a slow database can cause all replicas to continuously restart even though the application process itself is healthy. Use readiness to pull Pods from traffic when an essential dependency is temporarily unavailable, and focus liveness on internal faults that prevent the process from continuing.

### Node Failures Are Not Handled Immediately

Kubelet sends heartbeats and updates its Lease so the control plane can track node health. When heartbeats are missed beyond the allowed timeout, the node controller marks the node `NotReady` or `Unknown` and adds appropriate taints, typically `node.kubernetes.io/not-ready` or `node.kubernetes.io/unreachable`.

Pods created via the API typically carry a default 300-second toleration for these `NoExecute` taints, unless overridden by the Pod or cluster configuration. Consequently, Pods may stay in `Unknown` state or remain bound to the failed node for a period before eviction occurs. Only after the Pod is deleted does the Deployment/ReplicaSet create a replacement.

DaemonSet Pods have special tolerations for certain unready node conditions to preserve their role as node agents. Pods managed by a DaemonSet should not be interpreted as ordinary application replicas.

A PDB (PodDisruptionBudget) governs voluntary disruptions through the Eviction API, such as a `drain` operation. A PDB cannot prevent sudden power loss or network loss on a node. Involuntary disruptions can still drop healthy Pods below the PDB threshold; a PDB does not create replacement capacity.

## Preparing a Safe Lab Environment

You will need:

- `kubectl` pointing to a test cluster;
- permissions to create namespaces, Deployments, Services, and read Pods/Events;
- a container registry reachable by nodes;
- at least one node for container/Pod exercises; the node failure exercise requires a separate cluster with at least two worker nodes;
- a terminal capable of running `kubectl`.

Before proceeding, confirm the context:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
~~~

Create the lab namespace:

~~~bash
kubectl create namespace self-healing-lab
~~~

Do not run intentional Pod deletion or node shutdown steps on production or shared clusters. If your current cluster has only one node, complete the process/Pod exercises in the lab namespace and use a dedicated Kind cluster for the node failure exercise.

## Creating a Sample App with Readiness and Liveness Probes

The sample application uses BusyBox `httpd`. The `httpd` process runs at PID 1; two marker files let us control probes independently:

- `/tmp/ready` controls the readiness probe;
- `/tmp/live` controls the liveness probe.

Deleting the ready marker switches the Pod to NotReady while keeping the container running. Deleting the live marker causes the liveness probe to fail and kubelet to restart the container. When the container restarts, the startup script recreates both markers.

Create `self-healing-demo.yaml` with the following contents:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: self-heal-demo
  namespace: self-healing-lab
  labels:
    app: self-heal-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: self-heal-demo
  template:
    metadata:
      labels:
        app: self-heal-demo
    spec:
      terminationGracePeriodSeconds: 10
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                topologyKey: kubernetes.io/hostname
                labelSelector:
                  matchLabels:
                    app: self-heal-demo
      containers:
        - name: app
          image: busybox:1.36.1
          command:
            - /bin/sh
            - -c
          args:
            - |
              mkdir -p /www
              echo "self-healing demo" > /www/index.html
              touch /tmp/live /tmp/ready
              echo "demo process started"
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -f /tmp/ready
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 1
          livenessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - test -f /tmp/live
            initialDelaySeconds: 5
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: self-heal-demo
  namespace: self-healing-lab
spec:
  selector:
    app: self-heal-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Apply the manifest:

~~~bash
kubectl apply -f self-healing-demo.yaml
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
kubectl get deployment,replicaset,pods -n self-healing-lab -o wide
kubectl get service,endpointslice -n self-healing-lab
~~~

Expected result:

- Deployment has desired replicas = 2 and available replicas = 2.
- ReplicaSet manages two Pods.
- Both Pods are Running and Ready.
- Service selects both Pods via label `app=self-heal-demo`.
- EndpointSlice contains addresses of Ready Pods.

Record the Pod names and nodes for subsequent steps:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

If a Pod is not Ready, check the cause before proceeding:

~~~bash
kubectl describe pod <pod-name> -n self-healing-lab
kubectl logs <pod-name> -n self-healing-lab -c app
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

## Exercise 1: Readiness Fails Without Restarting Container

The goal is to observe the distinction between traffic-serving eligibility and process lifecycle.

Select a Pod:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo
~~~

Record the current restart count:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
~~~

Remove the readiness marker:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- rm /tmp/ready
~~~

Wait a few probe cycles and watch the status:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -w
~~~

In another terminal, check the endpoint:

~~~bash
kubectl get endpointslice -n self-healing-lab -l kubernetes.io/service-name=self-heal-demo -o yaml
~~~

Expected result:

- The Pod stays Running.
- The Pod transitions to `Ready=False`.
- Restart count does not increase.
- EndpointSlice marks this Pod's endpoint unready; the Service stops sending new traffic to that endpoint.
- ReplicaSet still sees the Pod exists, so it does not create a third Pod merely due to readiness failure.

Restore the marker:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- touch /tmp/ready
kubectl get pods -n self-healing-lab -l app=self-heal-demo
~~~

The Pod returns to Ready once the readiness probe succeeds. If a real application loses database connectivity, readiness can pull the Pod out of traffic while the dependency recovers; do not use a liveness probe to restart all replicas simultaneously because an external dependency is slow.

## Exercise 2: Liveness Fails and Kubelet Restarts Container

The goal is to observe a container being restarted inside the same Pod.

Choose a Ready Pod and delete the liveness marker:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- rm /tmp/live
~~~

Watch the Pod:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -w
~~~

The liveness probe checks every 5 seconds and requires two consecutive failures. After exceeding the threshold, kubelet terminates and restarts the container.

Inspect restart count, UID, and container state:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -o jsonpath='{.metadata.uid}{" "}{.status.containerStatuses[0].restartCount}{" "}{.status.containerStatuses[0].state}{"\n"}'
kubectl describe pod <pod-name> -n self-healing-lab
kubectl logs <pod-name> -n self-healing-lab -c app --previous
~~~

Expected result:

- Pod name and UID remain unchanged.
- Container restart count increments by at least one.
- The Pod may temporarily become NotReady while the container restarts.
- The startup script recreates the markers, `httpd` starts again, and the Pod returns to Ready.
- Events record liveness probe failure and kubelet killing the container.

If a container restarts repeatedly, its status may enter `CrashLoopBackOff`. This is a backoff state where Kubernetes delays the next restart; it is not the root cause. Check terminated reason, exit code, `logs --previous`, probes, and resource limits.

## Exercise 3: Main Process Exits Unexpectedly

This exercise simulates the PID 1 process exiting without a probe failure.

Select a Ready Pod:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo
~~~

Send SIGTERM to the main process in the container:

~~~bash
kubectl exec -n self-healing-lab <pod-name> -c app -- kill -TERM 1
~~~

Watch the Pod and restart count:

~~~bash
kubectl get pod <pod-name> -n self-healing-lab -w
kubectl describe pod <pod-name> -n self-healing-lab
~~~

Expected result:

- The `httpd` process exits.
- Kubelet detects the container exited and restarts it because Deployment Pods use `restartPolicy: Always`.
- Pod UID does not change.
- Restart count increments.
- The Pod returns to Ready once the new process starts and probes succeed.

In real applications, termination signals should be handled to stop accepting new requests, finish in-flight requests, close connections, and flush data. Kubelet restarting a container does not guarantee in-progress business operations were completed.

## Exercise 4: Delete Pod and Observe Controller Creating Replacement Pod

This exercise simulates a Pod disappearing from the API. Unlike the previous two exercises, Kubernetes must create a new Pod.

Record the Pod name and UID:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
kubectl get pod <pod-name> -n self-healing-lab -o jsonpath='{.metadata.uid}{"\n"}'
~~~

Delete a Pod:

~~~bash
kubectl delete pod <pod-name> -n self-healing-lab
~~~

Watch the Deployment and Pods:

~~~bash
kubectl get deployment,replicaset,pods -n self-healing-lab -o wide -w
~~~

Expected result:

- The deleted Pod disappears from the list.
- ReplicaSet detects the Pod count is below desired replicas.
- ReplicaSet creates a new Pod.
- The new Pod has a different name and UID.
- Deployment returns to two Ready replicas if the cluster has sufficient capacity and scheduling constraints permit.

Inspect the replacement Pod's UID:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount
~~~

Deleting a Pod does not restart the old container. The new Pod gets a fresh writable filesystem layer; data stored only in the old Pod's ephemeral filesystem can be lost. If an application requires data to survive Pod replacement, design with PVCs, databases, or object storage.

Try comparing with an unmanaged Pod in the lab namespace:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: unmanaged-pod
  namespace: self-healing-lab
spec:
  containers:
    - name: pause
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Apply, delete the Pod, and observe:

~~~bash
kubectl apply -f unmanaged-pod.yaml
kubectl delete pod unmanaged-pod -n self-healing-lab
kubectl get pod unmanaged-pod -n self-healing-lab
~~~

Expected result: the Pod is not recreated. A standalone Pod object has no controller responsible for maintaining count. This is why application workloads are typically managed by Deployment, StatefulSet, Job, or DaemonSet.

## Exercise 5: Simulate Excluding a Node from Placement Using Taints

This exercise illustrates the effect of `NoSchedule` and `NoExecute` on a worker node. It is a controlled simulation of scheduling/eviction mechanics, not a complete simulation of hardware power loss.

Perform this only on a dedicated lab cluster with at least two worker nodes and sufficient capacity on the remaining node. A `NoExecute` taint can evict Pods lacking a toleration on the target node; do not use on shared or production nodes.

First, scale the Deployment to three replicas for easier observation:

~~~bash
kubectl scale deployment self-heal-demo -n self-healing-lab --replicas=3
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
kubectl get nodes -o wide
~~~

In the manifest, the sample Pod can be configured with a 30-second `NoExecute` toleration for this lab key. The `NoExecute` toleration allows existing Pods to stay for 30 seconds; Pods without a `NoSchedule` toleration will not be newly placed onto that node by the scheduler.

For the sample Deployment above, to run this simulation, add the following to `spec.template.spec.tolerations` and reapply the manifest before tainting:

~~~yaml
tolerations:
  - key: lab.example.com/node-unavailable
    operator: Equal
    value: "true"
    effect: NoExecute
    tolerationSeconds: 30
~~~

Apply the change and wait for the rollout to complete:

~~~bash
kubectl apply -f self-healing-demo.yaml
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
~~~

Check Pod placement after the rollout, then select a worker node running at least one `self-heal-demo` Pod. Inspect other workloads on that node. Do not choose a control-plane node.

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Then add two taints with the same key but different effects:

~~~bash
kubectl taint node <worker-node> lab.example.com/node-unavailable=true:NoSchedule
kubectl taint node <worker-node> lab.example.com/node-unavailable=true:NoExecute
~~~

After adding the taints, observe:

~~~bash
kubectl get nodes
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide -w
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

Expected result:

- The node carries the `NoSchedule` taint and does not accept new Pods lacking a matching toleration.
- Existing Pods with the 30-second `NoExecute` toleration can continue running during the toleration window.
- Once the window expires, those Pods are evicted.
- ReplicaSet creates replacement Pods.
- Scheduler places new Pods onto healthy nodes with sufficient capacity.
- Replacement Pods have new UIDs and the Deployment returns to the desired replica count.

If Pods are not recreated or scheduled, check whether remaining nodes have sufficient requests/allocatable capacity, Pod affinity, taints/tolerations, quotas, and Pod IP capacity.

Remove the taints immediately after observing:

~~~bash
kubectl taint node <worker-node> lab.example.com/node-unavailable:NoSchedule-
kubectl taint node <worker-node> lab.example.com/node-unavailable:NoExecute-
kubectl get nodes
~~~

This simulated taint can affect any Pod on the target node, including system agents lacking a matching toleration. Only use a dedicated lab worker node. Do not add a `NoSchedule` toleration to the application in this exercise, because the goal is to prevent the scheduler from placing new Pods on the excluded node.

## Exercise 6: Simulate Worker Node Disconnection in a Dedicated Kind Cluster

The taints in the previous exercise tested scheduling and eviction mechanics. To observe an actual node losing connectivity, you can use a dedicated Kind cluster with one control plane and two workers.

Create `kind-multi-node.yaml`:

~~~yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
~~~

Create the dedicated cluster:

~~~bash
kind create cluster --name self-healing-lab --config kind-multi-node.yaml
kubectl config use-context kind-self-healing-lab
kubectl get nodes -o wide
~~~

Create the namespace and apply the application manifest from the earlier section. Scale to three replicas:

~~~bash
kubectl create namespace self-healing-lab
kubectl apply -f self-healing-demo.yaml
kubectl scale deployment self-heal-demo -n self-healing-lab --replicas=3
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Verify the three Pods are distributed across the workers and the remaining worker has enough capacity. Preferred pod anti-affinity in the manifest encourages spreading Pods by hostname, though it is not strict. If all three Pods land on a single worker, adjust placement or recreate the lab to achieve suitable distribution before testing.

Find the Kind container names corresponding to worker nodes:

~~~bash
docker ps --filter "label=io.x-k8s.kind.cluster=self-healing-lab" --format "{{.Names}}"
~~~

In Kind, worker container names typically look like `self-healing-lab-worker` and `self-healing-lab-worker2`. Match the container list against node names from `kubectl get nodes`. Select only a worker, keeping the control plane running so the API server remains reachable.

Stop one worker container to simulate node power/network loss:

~~~bash
docker stop <kind-worker-container>
~~~

Watch nodes, Pods, and Events:

~~~bash
kubectl get nodes -w
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide -w
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

Observed progression may include:

1. The node stops sending heartbeats/Lease updates.
2. After the node failure detection timeout, the node's condition transitions to `NotReady` or `Unknown`.
3. The control plane adds `not-ready` or `unreachable` taints.
4. Pods on the failed node may stay in `Unknown` state during the toleration window.
5. Once eviction occurs, ReplicaSet creates replacement Pods.
6. The scheduler places replacement Pods onto the healthy worker if sufficient capacity and constraints allow.
7. The Deployment returns to full Ready replicas after containers start and probes succeed.

Wait times depend on `node-monitor-grace-period`, taint eviction, `tolerationSeconds`, and cluster configuration. API-created Pods typically have a 300-second toleration for `not-ready`/`unreachable` taints unless configured otherwise. Do not judge the exercise failed simply because Pods are not replaced the instant the node stops.

After observing replacement Pods and Deployment status, restart the worker:

~~~bash
docker start <kind-worker-container>
kubectl get nodes -w
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
~~~

Confirm the node returns to `Ready`, DaemonSets on the node resume, and no lab workloads remain in abnormal state. If the worker recovers after old Pods have already been evicted, new Pods may continue running on the remaining node; Kubernetes does not automatically move them back to the recovered node.

## Exercise 7: Comparing Intentional Drain with Node Failure

Drain is a voluntary maintenance operation. Node failure is an involuntary disruption. Both can cause Pods to be recreated, but their handling paths and impact on PDBs differ.

Create a PDB for the three-replica Deployment:

~~~bash
kubectl scale deployment self-heal-demo -n self-healing-lab --replicas=3
kubectl rollout status deployment/self-heal-demo -n self-healing-lab
~~~

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: self-heal-demo-pdb
  namespace: self-healing-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: self-heal-demo
~~~

Apply and check the budget:

~~~bash
kubectl apply -f self-heal-demo-pdb.yaml
kubectl get pdb -n self-healing-lab
~~~

In a multi-worker cluster, choose a worker node running lab Pods. Cordon and then drain that worker:

~~~bash
kubectl cordon <worker-node>
kubectl drain <worker-node> --ignore-daemonsets --timeout=5m
~~~

Drain uses the Eviction API and respects PDBs. If the PDB forbids further disruption, drain may block until enough Pods are healthy or the budget changes. DaemonSet Pods are skipped with `--ignore-daemonsets`; they are managed under their own lifecycle.

Verify Pod replacement and application status, then uncordon:

~~~bash
kubectl get pods -n self-healing-lab -l app=self-heal-demo -o wide
kubectl get pdb -n self-healing-lab
kubectl uncordon <worker-node>
~~~

Comparison with node failure:

| Attribute | Drain | Node Failure |
| --- | --- | --- |
| Cause | Planned maintenance | Power, network, kubelet, or infrastructure loss |
| Mechanism | Eviction API | Node condition, taint, and eviction after timeout |
| PDB | Checked by Eviction API | Cannot prevent involuntary disruption |
| Graceful shutdown | Kubelet can execute if node is still running | Not guaranteed if node drops abruptly |
| Replacement Pod timing | Typically starts upon eviction | Can be delayed by node failure detection and toleration |
| Risks | Drain blocked or Pods unschedulable | Old Pod may still run under network partition; volumes may not detach yet |

PDBs help control proactive maintenance. They are not an HA mechanism replacing replicas, topology spread, or spare capacity.

## Differences Between Deployment, StatefulSet, Job, and DaemonSet

Not all workloads create replacements in the same way.

| Workload | Behavior When Pod Fails/Is Lost | What to Verify |
| --- | --- | --- |
| Deployment/ReplicaSet | Maintains replica count; creates new Pod when old Pod is deleted | Ready replicas, Pod UID, placement, and Service endpoints |
| StatefulSet | Recreates Pods by ordinal and stable identity | Existing PVC, attach/detach, data, fencing, and startup ordering |
| Job | Retries Pods per backoffLimit and Job status | Attempt count, side effects, idempotency, and checkpoints |
| CronJob | Creates Jobs on schedule; Jobs manage Pods | concurrencyPolicy, missed schedules, and job history |
| DaemonSet | Maintains a Pod on each eligible node | Agent Pods on new and lost nodes |
| Standalone Pod | No controller to automatically recreate after deletion | Migrate to an appropriate controller if persistence/availability is needed |

### Stateful Workloads and Dual-Writer Risks

StatefulSets generally preserve Pod names by ordinal, such as `database-0`. When a Pod is recreated, its name may stay the same while its UID changes. The PVC bound to that ordinal can be reused. However, volume attach/detach can take time and is constrained by the CSI driver, access mode, or zone.

If the old node is merely network-partitioned while the process keeps running with write access, creating a replacement Pod on another node can result in two processes writing simultaneously. For databases or stateful storage systems, fencing, leases, quorum, or storage/application-layer protection are needed before granting write authority to the new instance.

Do not delete a PVC just to let a new Pod start. First determine what data must be preserved, whether the volume has detached, whether the storage backend supports safe reattachment, and what the application's recovery procedure requires.

### Jobs and Duplicate Processing

A Job may create a new Pod when a prior Pod fails, but it does not guarantee work runs exactly once. If a worker sends a side effect to an external system and then loses its node before recording completion, the retry attempt may repeat that operation.

Job-processing applications should use idempotency keys, checkpoints, or appropriate transactions. Inspect attempt counts and Job status:

~~~bash
kubectl get jobs,pods -n self-healing-lab
kubectl describe job <job-name> -n self-healing-lab
kubectl get events -n self-healing-lab --sort-by=.lastTimestamp
~~~

## Collecting Evidence to Confirm Self-Healing

Do not rely solely on `Running` status. Collect evidence across multiple layers:

| Evidence | Command or Source | Question |
| --- | --- | --- |
| Desired/current replicas | `kubectl get deployment` | Does the controller have the desired number of Pods? |
| Pod UID and node | `kubectl get pods -o wide` | Is this the old Pod or a replacement? Which node is it on? |
| Restart count | `kubectl get pod -o jsonpath` | Did a container restart inside the same Pod? |
| Probe and termination events | `kubectl describe pod` | Why did kubelet terminate the container? |
| Previous container logs | `kubectl logs --previous` | What did the process log before restarting? |
| Controller history | `kubectl get rs` | Which ReplicaSet created the replacement Pod? |
| Node condition/taint | `kubectl describe node` | Does the node have NotReady, Unknown, or pressure conditions? |
| Scheduling | Pod events | Is the new Pod Pending due to resource shortage or placement constraints? |
| Service endpoints | `kubectl get endpointslice` | Are only Ready Pods included in endpoints? |
| Application health | metrics, logs, traces | Have requests and business functionality recovered? |

Combined inspection commands:

~~~bash
kubectl get deployment,replicaset,pods -n self-healing-lab -o wide
kubectl get nodes
kubectl get pdb -n self-healing-lab
kubectl get events -A --sort-by=.lastTimestamp
kubectl describe pod <pod-name> -n self-healing-lab
kubectl logs <pod-name> -n self-healing-lab -c app --previous
kubectl get endpointslice -n self-healing-lab
~~~

In large clusters, filter by namespace, labels, and time range to avoid mixing events from other workloads. Record Pod UID, node name, image version, timestamps, and release ID in incident timelines.

## Diagnosing When No Replacement Pod Appears

| Symptom | Common Cause | Troubleshooting Direction |
| --- | --- | --- |
| Container restarts while Pod UID is unchanged | kubelet restarted container per restartPolicy or liveness | Check restartCount, probe events, and container state |
| Pod NotReady without restarting | readiness probe failing | Check probe config, dependencies, and EndpointSlice |
| Pod deleted with no replacement created | Standalone Pod or controller no longer has desired replicas | Check ownerReferences, Deployment/ReplicaSet status |
| New Pod Pending | Insufficient capacity, quota, or placement constraint | Check FailedScheduling events, requests, taints, affinity, PVC |
| Node NotReady while Pod not yet deleted | Node failure detection/toleration has not expired | Check node conditions, taints, and tolerationSeconds |
| Replacement Pod not Ready | Image pull, startup, probe, config, or dependency error | Describe Pod, check logs, events, and Secret references |
| PVC fails to attach | Volume still attached to old node, topology, or CSI error | Check PVC/PV events, VolumeAttachment, and CSI logs |
| Service still unrecovered | No Ready endpoints or application logic error | Check EndpointSlice, readiness, request metrics, and traces |
| Job executes duplicate side effects | Retry after node loss or ambiguous timeout | Check idempotency, checkpoints, and transactions |
| Node recovers but agent is missing | DaemonSet not yet running or node no longer eligible | Check DaemonSet status, taint/toleration, and node labels |

When a Pod is Pending, do not blindly scale replicas up further. Identify which resource type the scheduler lacks and whether the node pool can supply replacement capacity. If no suitable node exists, the controller can still create Pods, but the scheduler cannot move them to Running.

## Exercise Completion Criteria

| Exercise | Evidence to Collect | Pass Outcome |
| --- | --- | --- |
| Readiness failure | Ready condition, restartCount, and EndpointSlice | Pod NotReady, no restart, endpoint no longer receives traffic |
| Liveness failure | Probe events, restartCount, and Pod UID | Container restarts in same Pod, Pod UID preserved |
| Process exit | Terminated state and restartCount | kubelet restarts container in same Pod |
| Pod deletion | ReplicaSet, Pod name, and UID | Controller creates new Pod with different UID |
| Node taint simulation | Node taints, Pod events, and node placement | Pod evicted after toleration, new Pod placed on healthy node |
| Node failure | Node NotReady/Unknown, eviction, and replacement Pod | Workload recovers on healthy node when capacity suffices |
| Drain/PDB | disruptionsAllowed and drain result | Voluntary eviction respects PDB |
| Stateful/Job review | PVC, retry count, and business data | Plan exists to prevent data loss or duplicate side effects |

Record before/after details for each exercise: Pod name, UID, node, restartCount, Ready condition, available replicas, and timestamps. A recovery is considered complete when the workload reaches desired state and service/business health returns, not merely when a new Pod appears.

## Lab Environment Cleanup

If running only inside your current cluster, delete the lab namespace after saving results:

~~~bash
kubectl delete namespace self-healing-lab
~~~

If you created a dedicated Kind cluster, switch to the appropriate context before deleting it:

~~~bash
kubectl config get-contexts
kind delete cluster --name self-healing-lab
~~~

Deleting the Kind cluster removes the lab cluster along with all workloads and data inside it. Do not run this command with any other cluster name or production context.

## Operational Principles

- Distinguish container restarts, Pod replacement, and node recovery using Pod UID, restartCount, and node placement.
- Use readiness to control traffic, liveness to detect processes needing restart, and startup probes for slow-starting applications.
- Design probes around actual recovery capability; avoid liveness depending directly on external services.
- Choose Deployment, StatefulSet, Job, or DaemonSet to match workload lifecycle.
- Reserve spare capacity and topology so replacement Pods have somewhere to run.
- Understand node failure detection, taints, and tolerations before setting expectations on recovery time.
- Use PDBs to protect voluntary disruptions; do not treat PDBs as protection against node failures.
- Verify PVCs, attach/detach, fencing, and idempotency for stateful workloads.
- Monitor logs, metrics, events, EndpointSlices, and application SLOs to confirm recovery.
- Run fault injection in an isolated environment with a restoration and cleanup plan.

Kubernetes self-healing is a collaboration between kubelet, node controller, scheduler, and workload controllers. Kubelet can restart containers within the same Pod; ReplicaSet/Deployment creates new Pods when replicas are missing; the node controller and eviction handle Pods on disconnected nodes; the scheduler finds suitable nodes for replacement Pods. A system has truly recovered only when new Pods are Ready, Services have healthy endpoints, data remains consistent, and the application continues meeting business requirements.
