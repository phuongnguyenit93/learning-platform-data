# Investigating Rollouts Stuck Due to Insufficient Capacity or Unready New Version

> **Chapter:** Incident and Diagnostics  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; practicing traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud.

A stuck rollout typically falls into two broad cause groups. The first group is **inability to allocate capacity for the new version**: Pods stay in Pending due to insufficient CPU/memory requests, quota, matching nodes, IPs, or volumes. The second group is **the new version has been created but is not ready to serve**: image/config errors, container crashes, prolonged startup, failing readiness probes, or application dependency incompatibility. Both groups can occur simultaneously and must be distinguished using Deployment, ReplicaSet, and Pod states, scheduler events, and application logs.

In a Rolling Update, the controller orchestrates scaling up the new ReplicaSet and scaling down the old ReplicaSet according to the `maxSurge` and `maxUnavailable` budgets. If new Pods cannot be scheduled or do not become Available, the controller may retain old Pods and fail to progress to the new revision. Accurate investigation helps the operations team choose between adding capacity, fixing configuration/application issues, adjusting batch sizing, pausing the rollout, or performing a controlled rollback.

After this lesson, learners can:

- Read Deployment, ReplicaSet, Pod states, and rollout conditions to find the blocked step.
- Distinguish Pods Pending due to the scheduler from Pods running but not yet Ready/Available.
- Calculate the impact of `maxSurge` and `maxUnavailable` on capacity during a rollout.
- Investigate CPU/memory requests, node allocatable capacity, ResourceQuota, scheduling constraints, storage, and Pod IPs.
- Diagnose image pulls, ConfigMaps/Secrets, init containers, startup/readiness/liveness probes, and application errors.
- Distinguish genuine readiness failures from misconfigured probes or unnecessary dependencies.
- Understand the role of `minReadySeconds` and `progressDeadlineSeconds`.
- Handle stuck rollouts on Kubernetes or VM/cloud groups.
- Choose to pause, pre-scale, change batch size, roll forward, or roll back based on evidence.
- Practice the runbook and record verifiable recovery decisions.

## 1. Identifying Where the Rollout Is Stuck

Do not start by restarting or deleting Pods. First, determine which condition the Deployment is waiting on and what state the new targets are in.

### 1.1. States to Distinguish

| State | Meaning | Next Question |
|---|---|---|
| Desired replicas | Number of replicas requested in spec | Are HPA/GitOps actively changing this number? |
| Updated replicas | Replicas belonging to the new Pod template | Has the new ReplicaSet been created and scaled? |
| Ready replicas | Pods with readiness condition True | Why are probes or the application blocking Ready? |
| Available replicas | Pods continuously Ready for `minReadySeconds` | Have the new Pods been stable long enough? |
| Unavailable replicas | Replicas not yet Available | Are Pods missing, Pending, NotReady, or waiting for stability? |
| Progressing condition | Deployment controller progress record | What do the condition/reason/message say? |
| ProgressDeadlineExceeded | No progress recorded within the configured deadline | Which Pod or ReplicaSet is blocking the rollout? |

A Pod in the **Running** phase does not mean the Pod is Ready. A Ready Pod is also not necessarily Available if `minReadySeconds` has not elapsed. A Deployment can have enough `updatedReplicas` without having enough `availableReplicas`.

### 1.2. Common Pod States

| Pod state/reason | Common symptoms | Investigation direction |
|---|---|---|
| **Pending** | Pod is not assigned to a node or has not finished initialization | Scheduler events, quota, node capacity, PVC, IP |
| **ContainerCreating** | Scheduled, but container is not yet running | Image pull, volume mount, CNI, secret/config |
| **ErrImagePull / ImagePullBackOff** | Cannot pull the image | Image name/digest, registry, pull secret, network |
| **CreateContainerConfigError** | Cannot build container config | ConfigMap/Secret/key/env/volume reference |
| **Init:Error / Init:CrashLoopBackOff** | Init container failed | Init logs, dependency, migration/init script |
| **CrashLoopBackOff** | Container starts and exits repeatedly | Current/previous logs, exit code, config, resources |
| **Running, Ready=False** | Process is running but not considered ready | Readiness probe, readiness gate, app health |
| **Prolonged Terminating** | Old Pod has not terminated | preStop, SIGTERM, grace period, stuck node |

### 1.3. Four Starting Commands

~~~bash
kubectl get deployment <deployment-name> -n <namespace> -o wide
kubectl describe deployment <deployment-name> -n <namespace>
kubectl get rs -n <namespace> -l app=<app-label>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
~~~

Replace the placeholders with the actual Deployment name, namespace, and label. Use the same label selector to compare the old/new ReplicaSets and the Pods belonging to the workload.

Then inspect the rollout:

~~~bash
kubectl rollout status deployment/<deployment-name> -n <namespace> --timeout=30s
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

The 30-second timeout on the status command only limits how long the observation command waits; it does not stop or roll back the rollout automatically.

## 2. Understanding the RollingUpdate Budget

Two parameters determine how many extra Pods the controller may create and how many Available Pods may be missing during a version replacement.

- **maxSurge:** the number of Pods above desired replicas that the rollout is allowed to create.
- **maxUnavailable:** the maximum number of Pods that can be unavailable relative to desired replicas due to the rollout.

With desired replicas \(D\), effective surge \(S\), and effective unavailable \(U\), the basic planning bounds are:

\[
P_{peak}\approx D+S
\]

\[
A_{min}\approx D-U
\]

When using percentages:

- `maxSurge` is rounded **up**.
- `maxUnavailable` is rounded **down**.

If these two fields are omitted, RollingUpdate defaults to 25% for each. For small workloads, 25% `maxUnavailable` can round down to 0: for example, 3 replicas yield unavailable = 0, while 25% surge rounds up to 1. In that case, the rollout must create a new Pod before scaling down an old Pod; if the new Pod cannot be scheduled, progress will wait.

For example, 10 replicas with `maxSurge` 25% and `maxUnavailable` 25%: \(S=3\), \(U=2\). The controller can use at most 3 surge Pods and the rollout may allow Available to drop to 8 within the budget. This is an orchestration limit, not a guarantee that the scheduler can allocate the Pods.

### 2.1. Why Can `maxUnavailable` Equal to 0 Cause a Rollout to Wait?

With 10 replicas, `maxSurge` 2, and `maxUnavailable` 0, the controller must create new Pods and wait for them to become Available before scaling down old Pods per the zero-unavailable budget. If two new Pods are Pending due to insufficient capacity, old Pods must remain to maintain availability; the rollout has no further room to progress.

This is capacity-protection behavior. Increasing `maxSurge` only increases resource demand. If the cluster has no headroom, you need to pre-scale, add suitable nodes, or consider a different batch size after evaluating SLOs.

### 2.2. Both Values Cannot Be 0 Simultaneously

RollingUpdate requires at least one of the two budgets to allow the controller to make progress. Do not set both `maxSurge` to 0 and `maxUnavailable` to 0 simultaneously.

### 2.3. Terminating Pods and Observed Pod Count

Old Pods may remain in the Terminating state while processes drain. The total observed Pod objects may exceed \(D+S\), because the surge limit does not count Terminating Pods as normal active Pods. When planning capacity, still account for the requests/resources of containers that have not exited until those resources are released.

### 2.4. Configuration Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 10
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.test/payments@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
~~~

Replace the image digest placeholder with a verified digest. Probe configuration must reflect actual application behavior; do not copy sample thresholds verbatim into production.

## 3. Branch A: New Pods Pending Due to Insufficient Capacity or Scheduling Failure

If new Pods are Pending, inspect scheduler reasons and admission checks before modifying the application. The scheduler places Pods based on requests and placement constraints, not solely on the CPU usage visible on a dashboard.

### 3.1. Checking Pod and Scheduler Events

~~~bash
kubectl describe pod <new-pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl get nodes
kubectl describe node <node-name>
~~~

In the Events section, look for messages such as:

- Insufficient cpu or Insufficient memory.
- Too many pods.
- Node affinity/selector not satisfied.
- Untolerated taint.
- Pod affinity/anti-affinity or topology spread not satisfied.
- PVC not Bound or volume cannot be attached/mounted.
- ResourceQuota exceeded.

Read all events related to the new Pod; a single Pod may encounter multiple sequential constraints.

### 3.2. Requests and Node Allocatable

The scheduler relies primarily on resource requests. A node with low CPU usage can still reject a Pod if allocated requests are nearly exhausting allocatable capacity.

Distinguish:

- **Capacity:** total hardware/VM resources reported by the node.
- **Allocatable:** resources Kubernetes allows workloads to use after subtracting reservations for the system/kubelet.
- **Requested/allocated:** total requests accounted for by the scheduler for Pods on the node.
- **Actual usage:** CPU/memory currently in use at the time of observation.

~~~bash
kubectl describe node <node-name>
kubectl top nodes
kubectl top pods -n <namespace>
~~~

`kubectl top` is useful for viewing usage but does not replace the Allocated resources section in `kubectl describe node`. Compare the new Pod's requests against remaining allocatable capacity on each eligible node.

### 3.3. Calculating Effective Pod Requests

When planning, sum the requests of concurrently running containers, account for the maximum request of init containers according to scheduler rules, and add Pod overhead if present. Different Kubernetes versions may handle restartable init sidecars with specific semantics; consult the documentation for the exact cluster version to calculate accurately.

Simple example with a Pod having two concurrently running containers:

- App container: 500m CPU, 768Mi memory.
- Sidecar: 100m CPU, 128Mi memory.

The minimum concurrent request of the two containers is 600m CPU and 896Mi memory, before accounting for effective init-container requests and Pod overhead. If you only look at the app container, capacity forecasts will be lower than reality.

Do not lower requests just to make a Pod schedulable without verifying actual usage and SLOs. Requests lower than usage can overcommit nodes and cause eviction/throttling when load increases.

### 3.4. ResourceQuota and LimitRange

Namespace quotas can block surge Pods even when the cluster still has node capacity.

~~~bash
kubectl get resourcequota -n <namespace>
kubectl describe resourcequota -n <namespace>
kubectl get limitrange -n <namespace>
kubectl describe limitrange -n <namespace>
~~~

Check quotas for:

- Total CPU/memory requests and limits.
- Pod count.
- PVC/storage requests.
- Other resources managed by the namespace.

LimitRange can apply default values or reject Pods if requests/limits are invalid. Adjusting quotas must be based on cluster capacity and policy, not merely increasing quotas to bypass real node limits.

### 3.5. Node Selector, Affinity, and Taints

A Pod can stay Pending even when the cluster has CPU/memory available because no node satisfies placement:

- `nodeSelector` points to a label that no longer exists.
- Required node affinity does not match any node.
- Node has a taint that the Pod lacks a toleration for.
- Required pod anti-affinity prevents placement near other Pods.
- Topology spread constraint cannot satisfy skew or zone requirements.
- The required node pool has no nodes yet or is at its limit.

~~~bash
kubectl get nodes --show-labels
kubectl describe node <node-name>
kubectl get pods -n <namespace> -o wide
~~~

Do not remove affinity/tolerations arbitrarily. Constraints may be protecting zone redundancy, isolation, or license boundaries. Verify the intent of each constraint against the workload architecture before making changes.

### 3.6. Pod Limit and IP Capacity

Nodes have a Pod count limit; CNI/IPAM can also run out of addresses. If a node still has CPU/memory but has reached its Pod limit or cannot allocate an IP, new Pods still cannot run.

Check:

- Number of Pods running on each node.
- CNI/IPAM events and subnet IP utilization.
- ENI/IP address limits by instance type/cloud provider.
- Pod density and max Pods per node configuration.
- Whether the node pool can scale out in the right subnet/zone.

### 3.7. PVC, PV, and Volume Attachment

Storage can block scheduling or container startup:

- PVC is not Bound.
- StorageClass/provisioner error.
- PV topology does not match the zone/node.
- Node volume attach limit has been reached.
- Access mode does not support how multiple Pods mount the volume.
- Filesystem mount or permission error.

~~~bash
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get pv
kubectl get storageclass
~~~

Do not delete a PVC/PV or detach a volume to "retry" without verifying data and writer state. For stateful workloads, follow the corresponding storage/controller runbook.

### 3.8. Image Pull and Admission Are Not Always Capacity Issues

A Pod that has already been scheduled but remains in ContainerCreating or ImagePullBackOff can be mistaken for insufficient capacity. Check image digest/name, registry reachability, `imagePullSecrets`, rate limits, admission webhooks, and policies. Having the scheduler pick a node does not mean the container launched successfully.

## 4. Branch B: Pod Is Running but the New Version Is Not Ready

If a Pod is Running with `Ready=False`, inspect Pod conditions and probe events before adjusting the rollout strategy. The application may not have finished starting, loaded config, or connected to dependencies, or the readiness endpoint may be returning errors.

### 4.1. Distinguishing the Three Probes

| Probe | Question | On Failure |
|---|---|---|
| Startup | Has the application finished starting? | Kubelet continues checking startup; liveness/readiness are not executed until startup succeeds |
| Readiness | Can the Pod receive traffic right now? | Pod is marked NotReady and removed from normal Service endpoints |
| Liveness | Is the process still functioning per recovery criteria? | Kubelet restarts the container after the configured failure threshold |

Do not use liveness to check flaky dependencies if the result is restarting the entire Pod. A transient dependency failure should generally affect readiness or request handling by design, not necessarily force a process restart.

### 4.2. Startup Probe and Slow-Starting Applications

A startup probe is suited for applications that need time to load models, warm caches, or initialize the runtime. Without a startup probe, a liveness probe can restart the application before startup finishes. Database migrations should be managed as a controlled deployment step rather than letting every replica run migrations concurrently at startup.

Check:

- Whether the startup endpoint/path/port is correct.
- Whether `failureThreshold` times `periodSeconds` covers the actual startup time.
- Whether init containers have completed.
- Whether image pull and mounts are taking too long.
- Whether startup is blocked by DNS, secrets, certificates, or dependencies.

Do not increase thresholds indefinitely to mask a hung startup. Compare against normal startup duration and application logs.

### 4.3. Readiness Probe

Readiness should reflect the Pod's ability to serve requests. Check:

- Correct scheme, host, path, and port.
- Endpoint does not require misconfigured authentication.
- Application binds to the right interface.
- Timeout is sufficient for the probe without being excessively long.
- Response status and body match the contract.
- Which dependencies are genuinely mandatory for receiving traffic.

Readiness should not depend on every optional service in a way that turns all replicas NotReady simultaneously when an auxiliary service fails. Conversely, if the database is a mandatory dependency for handling requests, readiness may need to reflect serving capability when the database is unavailable. Choose based on application semantics and avoid health checks that generate heavy load.

### 4.4. `minReadySeconds`

`minReadySeconds` requires a Pod to stay continuously Ready for a specified duration before the Deployment counts the Pod as Available. For example, if a Pod is Ready but `minReadySeconds` is 30, the rollout must wait 30 seconds of stability before counting that replica as Available.

If readiness flaps, the stability timer may have to restart. As a result, the rollout can be slow even though the Pod has already transitioned to `Ready=True`.

### 4.5. Checking Status and Events

~~~bash
kubectl get pod <new-pod-name> -n <namespace> -o yaml
kubectl describe pod <new-pod-name> -n <namespace>
kubectl logs <new-pod-name> -n <namespace> -c <container-name>
kubectl logs <new-pod-name> -n <namespace> -c <container-name> --previous
~~~

The `--previous` flag is useful when a container has restarted and you need logs from the prior run. If the Pod has init containers, read the logs of the specific init container.

## 5. Branch C: Container Crashes or Application Fails to Start

### 5.1. `CrashLoopBackOff`

`CrashLoopBackOff` is a waiting state with backoff between restarts; it does not describe the underlying cause on its own. Read the exit code, termination reason, and previous logs.

~~~bash
kubectl describe pod <new-pod-name> -n <namespace>
kubectl logs <new-pod-name> -n <namespace> --all-containers=true
kubectl logs <new-pod-name> -n <namespace> -c <container-name> --previous
~~~

Common causes:

- Wrong command/entrypoint or missing binary.
- Wrong environment variable/config.
- Expired secret/credential or missing key.
- Permission, filesystem, or certificate error.
- Process binds to the wrong port/interface.
- Incompatible dependency schema/API.
- Memory limit too low resulting in `OOMKilled`.
- Misconfigured liveness probe causing continuous container restarts.

### 5.2. Image and Artifact

Verify the image reference and digest:

- Does the registry/repository exist?
- Was the tag mutated or pointed to a different artifact?
- Does the digest match the approved artifact?
- Does the node have network/credentials to pull the image?
- Is the image architecture compatible with the node?
- Does the image have the expected entrypoint and user/permissions?

Prefer immutable image digests. Avoid mutable tags like `latest` for releases that require auditing and accurate rollback.

### 5.3. ConfigMap and Secret

Check resource name, namespace, key, volume mount, and env reference. A Pod can be created but fail to start if it references a nonexistent Secret/ConfigMap or is missing a required key.

Do not print secret values to terminals, logs, or tickets. Only verify resource existence, key names, version/rotation metadata, and access permissions through secure procedures.

### 5.4. Init Containers and Migrations

An init container can block the application container from starting. Read logs/events to determine whether init is waiting on a dependency, running a migration, or failing due to permissions/network. If migrations are placed in an init container, verify locking, idempotency, and behavior when multiple Pods initialize simultaneously.

If a migration changes schema, verify compatibility with the old version still serving traffic. Do not manually re-run migrations or roll back schema just because a rollout is stuck; migrations must have idempotency, locking, and a recovery plan.

### 5.5. Dependencies and Network

The application may run but fail to become Ready because it cannot reach a database, cache, broker, DNS, or external API. If authorized, check from the Pod/network namespace itself:

- DNS resolution and service discovery.
- NetworkPolicy, security groups, and routes.
- TLS certificates, trust store, and clock.
- Database authentication, connection pool, and schema.
- Broker topics/ACLs and consumer groups.
- External API quotas/rate limits.

Distinguish an unavailable dependency from an application that handles dependency errors improperly. An application should have clear timeouts, retry budgets, circuit breakers, and readiness behavior.

## 6. Investigating Deployment Conditions and Progress Deadline

### 6.1. Progressing Condition

The Deployment controller updates conditions to report progress. Inspect:

~~~bash
kubectl describe deployment <deployment-name> -n <namespace>
kubectl get deployment <deployment-name> -n <namespace> -o yaml
~~~

Read the fields:

- `status.conditions[].type`
- `status.conditions[].status`
- `status.conditions[].reason`
- `status.conditions[].message`
- `status.observedGeneration`
- `status.updatedReplicas`
- `status.readyReplicas`
- `status.availableReplicas`
- `status.unavailableReplicas`

`observedGeneration` shows whether the controller has observed the new spec generation. If the spec changes continuously due to HPA, GitOps, or a pipeline, compare desired state and generation at the time of investigation.

### 6.2. `ProgressDeadlineExceeded`

`progressDeadlineSeconds` sets the maximum duration a Deployment can go without recording progress before setting the `ProgressDeadlineExceeded` condition. This is a signal that the rollout is not progressing fast enough, not a root cause.

Kubernetes does not automatically roll back a Deployment solely because of this condition. The controller continues reconciling against the current state; operators or release automation must decide to pause, fix the cause, roll back, or roll forward.

Do not simply raise the deadline to make the condition disappear. First find the Pod/ReplicaSet blocking progress; increasing the deadline is only justified when normal startup has been measured and the old limit was too short.

### 6.3. Rollout Status and History

~~~bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get rs -n <namespace> -l app=<app-label> -o wide
~~~

Cross-check revisions, image digests, Pod templates, and replica counts across each ReplicaSet. Revision history helps identify the prior version but does not by itself prove that version is compatible with current schema/config.

## 7. Interactions with HPA, PDB, and Autoscalers

### 7.1. HPA Modifying Desired Replicas

HPA can scale `spec.replicas` up or down during a rollout. When desired replicas change, the percentage-based effective surge/unavailable Pod counts can also shift. Track HPA desired/current replicas and metrics on the same timeline as the Deployment.

~~~bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>
~~~

If GitOps/pipelines simultaneously write `spec.replicas`, desired-state contention can occur. Use a single clear ownership mechanism for replica count.

### 7.2. PodDisruptionBudget Is Not `maxUnavailable`

PDB protects against voluntary disruptions via the Eviction API, such as node drains. The Deployment controller uses `maxSurge`/`maxUnavailable` for RollingUpdate; PDB does not directly limit the number of Pods a Deployment deletes during a normal rollout.

Do not assume PDB is the reason a Deployment RollingUpdate is stuck. Verify the exact API/action being rejected and the specific events.

### 7.3. Cluster/Node Autoscaler

Pods Pending due to insufficient node capacity can trigger the node autoscaler, but scale-out has latency and constraints. Check:

- Whether autoscaling is enabled on the node pool.
- Min/max node counts and scale-out limits.
- Cloud quotas and instance capacity in the zone.
- Whether the node group matches Pod requests, labels, taints, and architecture.
- Whether the subnet has free IPs for creating nodes/Pods.
- Whether the Pod has PVC/topology constraints that make new nodes unusable.
- Whether autoscaler logs/events state a reason for not scaling.

If a node pool hits max size or cloud quota is exhausted, Pods can remain Pending for a long time even though the autoscaler is running.

## 8. Remediating the Insufficient Capacity Branch

Choose a fix based on the verified cause:

| Cause | Remediation | Check Before Proceeding |
|---|---|---|
| Node lacks CPU/memory requests | Pre-scale node pool or add matching nodes | Allocatable, quota, zone capacity |
| Namespace quota exhausted | Adjust quota per policy/capacity | Total requests/limits and tenant fairness |
| `maxSurge` too high for headroom | Reduce surge or use smaller batches | Capacity and rollout duration |
| `maxUnavailable` 0, surge cannot schedule | Add headroom; consider small unavailable if SLO allows | Load on remaining replicas |
| Node affinity/taint mismatch | Fix constraints or node labels/tolerations per design | Isolation and failure-domain policy |
| Pod IP/Pod limit exhausted | Expand IPAM/subnet or matching node pool | CNI limits and subnet free IPs |
| PVC/volume attach limit | Resolve storage topology/attachment | Data integrity and access mode |
| Unrealistic Pod requests | Re-measure and tune requests/limits | Peak usage, SLO, and OOM/throttling |

### 8.1. When to Reduce `maxSurge`?

Reduce `maxSurge` when the cluster cannot allocate many new Pods at once and the workload can tolerate slower progress. If `maxUnavailable` is 0, even a small surge still requires some headroom to create new Pods before scaling down old ones.

### 8.2. When to Increase `maxUnavailable`?

Only increase `maxUnavailable` when the application has sufficient spare capacity to serve load with fewer replicas. Calculate based on sustainable capacity at SLO, not instantaneous CPU usage. For workloads with few replicas, one unavailable Pod can represent a very large percentage.

### 8.3. Do Not Blindly Lower Requests

Lowering CPU/memory requests may allow Pods to schedule, but it causes overcommit. When real traffic rises, Pods can suffer throttling, OOMKilled, or eviction. Any request adjustment must be grounded in measurements and re-verified under load testing.

## 9. Remediating the Unready New Version Branch

| Cause | Symptom | Action |
|---|---|---|
| Slow startup | Startup probe has not succeeded | Measure startup time, check dependencies/init, tune probe reasonably |
| Wrong readiness | Running but `Ready=False` | Check endpoint/port/timeout and app readiness contract |
| `CrashLoopBackOff` | Container restarts repeatedly | Previous logs, exit code, config, permissions, OOM |
| Image pull | `ErrImagePull`/`ImagePullBackOff` | Digest, registry, pull secret, network, architecture |
| Config/Secret | `CreateContainerConfigError` or mount error | Resource/key/namespace/reference and RBAC |
| Dependency error | Logs show DNS/TLS/DB/broker timeouts | Route, credentials, quota, schema, and retry behavior |
| Long `minReadySeconds` | Pod Ready but not yet Available | Wait for stability window; verify whether that duration is needed |
| App regression | Probes green but business SLI fails | Synthetic/business tests, canary, and rollback/roll-forward |

### 9.1. Probes Must Not Mask Failures

Do not make readiness always return 200 just to keep the rollout moving. That can send traffic to Pods unable to serve it. Likewise, do not make liveness depend on a flaky database if restarting the process cannot fix the dependency.

Probes must check the exact state they represent:

- Startup: initialization has completed.
- Readiness: the Pod can accept requests.
- Liveness: the process needs a restart rather than being able to recover on its own.

### 9.2. Checking Business Health

Technical health endpoints can be green while business flows are broken. After Pods become Ready, run synthetic tests or check appropriate business metrics: transaction success, queue completion, data integrity, and downstream results.

## 10. Pause, Roll Back, or Roll Forward?

### 10.1. Pausing the Rollout

Pause when you need to stop the controller from replacing more Pods while investigating. For example:

~~~bash
kubectl rollout pause deployment/<deployment-name> -n <namespace>
~~~

Pausing does not fix existing Pods and does not replace draining/quarantining unhealthy targets. Record the state before pausing and ensure release automation/GitOps does not immediately overwrite the orchestration state.

### 10.2. Resuming After Fixing the Cause

~~~bash
kubectl rollout resume deployment/<deployment-name> -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace> --timeout=5m
~~~

Only resume once sufficient capacity is available, the Pod template is valid, and health gates pass. Monitor each ReplicaSet/Pod as progression continues.

### 10.3. Rollback

Rollback is appropriate when the new release introduces errors and the previous revision remains compatible with current schema, data, config, and dependencies.

~~~bash
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl rollout undo deployment/<deployment-name> -n <namespace>
kubectl rollout status deployment/<deployment-name> -n <namespace> --timeout=5m
~~~

If selecting a specific revision, verify the revision and artifact before using `--to-revision`. Do not roll back based solely on revision number without checking database migrations and side effects. With GitOps, update/revert the desired manifest in the repository per organizational process; if you only run undo directly on the cluster, the GitOps controller may reconcile back to the revision stored in Git.

### 10.4. Roll-Forward

Roll-forward is appropriate when the old version is no longer compatible with changed schema/data or when a new fix carries less risk than rolling back. Check whether the new release can run alongside old Pods during the transition period.

### 10.5. Rebuilding or Replacing Nodes

If a node/VM is broken, the image/OS cannot recover, or the capacity pool can no longer meet demand, you may need to replace the node/instance. For stateful workloads, verify fencing, quorum, persistent volumes, and backups before replacing. Do not force-delete Pods or detach disks before knowing whether the old writer is still active.

## 11. Runbook: Stuck Rollout in Production

Use this runbook to coordinate incidents. Substitute actual namespace, workload, thresholds, and communication channels for the service.

### 11.1. Containment

1. Record incident ID, release ID, namespace, Deployment, and start time.
2. Determine desired/updated/ready/available replica counts.
3. Pause the rollout if continuing to replace Pods could increase blast radius.
4. Check load balancer/backend health and current SLOs.
5. Keep healthy old Pods serving if policy and compatibility allow.
6. Do not delete Pods/PVCs or perform mass restarts without causal evidence.

### 11.2. Triage

1. New Pods Pending: read scheduler events, requests, quota, nodes, topology, IPs, and PVCs.
2. Pods ContainerCreating: check image pull, secrets/config, CNI, and volume mounts.
3. Pods Running/NotReady: check startup/readiness probes, logs, and dependencies.
4. Pods CrashLoopBackOff: check current/previous logs, exit codes, OOM, and config.
5. Pods Ready but Deployment not Available: check `minReadySeconds` and conditions.
6. Deployment `ProgressDeadlineExceeded`: find the root cause; do not wait for automatic rollback.

### 11.3. Selecting Remediation

- Insufficient capacity: pre-scale, fix node pool/quota/topology, or adjust batch size after evaluating SLOs.
- Wrong probe: fix endpoint/thresholds according to actual startup and readiness times.
- App/config error: fix artifact/config or roll back if compatible.
- Dependency error: restore dependency or roll forward with properly designed retry/backoff.
- Storage/network error: use platform runbook and protect data/identity.

### 11.4. Verification

1. New Pods schedule and are no longer Pending.
2. Containers do not restart abnormally.
3. Startup/readiness/liveness accurately reflect state.
4. Pods remain Ready and Available long enough.
5. Deployment updated/available replicas converge.
6. Runtime image digest and config revision are correct.
7. Synthetic/business tests pass.
8. Error rate, p95/p99, queues, and dependencies remain stable through the bake window.
9. Rollout status completes and target inventory is reconciled.
10. Record cause, evidence, actions, and follow-ups.

## 12. Cloud VMs and Managed Instance Groups

For VMs/instance groups, the equivalents are typically desired capacity, healthy instance count, launch template/image version, instance lifecycle, and health checks. State names and policies differ across cloud providers, but the layered investigation remains the same.

### 12.1. Inability to Provision Capacity

Check:

- Whether the autoscaling group/managed instance group has reached max size.
- Whether account/project quotas for VMs, vCPUs, disks, IPs, or NICs remain.
- Whether the instance type has capacity in the region/zone.
- Whether the subnet still has IP addresses.
- Whether the launch template/image version is valid.
- Whether the IAM/service account/instance profile has launch permissions.
- Whether disk snapshot/volume attachment succeeds.

### 12.2. Instance Created but Unhealthy

Distinguish:

- Provider/system health check.
- Guest OS boot/agent health.
- Load balancer application health check.
- Deployment agent/reporting status.

An instance showing Running in the control plane with a failed guest boot still cannot serve. An instance reachable via SSH whose application health check fails also should not receive traffic.

### 12.3. Rolling Policy and Minimum Healthy Capacity

Managed instance groups typically have equivalent settings for max surge, max unavailable, or minimum healthy percentage. Read the exact provider semantics and check:

- Number of instances allowed above desired capacity.
- Number of instances allowed to be temporarily unhealthy/replaced.
- Health check grace period.
- Warmup/cooldown and lifecycle hooks.
- Instance refresh status and failure reason.
- Quota/zone capacity when surge creation is needed.

Do not assume parameter names or rounding rules match Kubernetes. Use provider documentation and actual values in operations/events.

### 12.4. VM Startup and Health Checks

Check cloud-init/user-data, systemd/Windows services, deployment agents, image versions, secrets/certificates, boot logs, and application listeners. A health check grace period that is too short can mark instances unhealthy before the app finishes starting; one that is too long can delay detecting real failures.

### 12.5. Fleet Recovery

Pause instance refresh if the platform supports it and policy allows. Verify target health, artifact versions, and traffic before continuing. If rolling back a launch template, check whether the old image/OS is compatible with current data volumes and config.

## 13. Quick Diagnostic Matrix

| Observation | Priority Cause Group | Evidence to Gather | Initial Decision |
|---|---|---|---|
| New Pod Pending, event Insufficient CPU | Capacity/requests | Node allocatable, requests, quota | Pre-scale or adjust batch |
| Pod Pending, node selector/taint mismatch | Placement | Node labels, taints, affinity | Fix constraint per design |
| Pod Pending, PVC unbound | Storage | PVC/PV/StorageClass events | Fix storage provisioning/topology |
| Pod ContainerCreating/ImagePullBackOff | Artifact/registry | Pod events, pull secret, digest | Fix image/auth/network |
| Pod Running, Ready=False | Probe/app health | Conditions, probe events, logs | Fix readiness/app |
| Pod CrashLoopBackOff/OOMKilled | Runtime/resource/config | Previous logs, exit code, memory | Fix app/config/resources |
| Pod Ready but not Available | Stability window | `minReadySeconds`, Ready transitions | Wait or check readiness flap |
| `ProgressDeadlineExceeded` | Rollout not progressing | Deployment condition + Pod/RS events | Fix cause; do not wait for auto-rollback |
| VM Running but target unhealthy | Guest/app | Boot log, agent, LB health | Quarantine and investigate |
| Cannot create new VM | Cloud quota/capacity | Operation error, quota, zone | Raise quota/pick suitable zone/type |

## 14. Lab Exercise: Investigating a Stuck Rollout

Execute in a staging namespace or lab cluster. Do not intentionally induce failures in production.

1. **Create baseline.** Deploy a stateless application with 4 replicas, reasonable resource requests, and a readiness probe.
2. **Observe normal state.** Record Deployment, ReplicaSet, Pod conditions, Available replicas, and rollout duration.
3. **Simulate insufficient capacity.** In the lab cluster, constrain nodes/quotas or increase requests so surge Pods cannot be scheduled.
4. **Read scheduler events.** Clearly identify whether the failure is CPU/memory, quota, topology, Pod limit, or storage.
5. **Test `maxSurge`/`maxUnavailable`.** Compare `maxSurge` 1, `maxUnavailable` 0 with a configuration allowing unavailable replicas if the lab workload tolerates it.
6. **Restore capacity.** Add a node or return quota to a valid level; verify Pending Pods get scheduled.
7. **Simulate readiness failure.** Deploy an image with a failing readiness endpoint or misconfigured probe in the lab.
8. **Read logs and conditions.** Distinguish Running/NotReady Pods from `CrashLoopBackOff`.
9. **Test `minReadySeconds`.** Set a stability window and observe Pods becoming Ready before Available.
10. **Observe progress deadline.** Use a short deadline in the lab to observe the `ProgressDeadlineExceeded` condition; verify the Deployment does not automatically roll back.
11. **Pause and recover.** Pause the rollout, fix the cause, verify compatibility, then resume or roll back.
12. **Report.** Record symptom, evidence, root cause, action, SLO impact, and verification.

### 14.1. Tracking Table

| Point in Time | Deployment/RS state | Pod state/reason | Event/log evidence | Capacity/health | Action |
|---|---|---|---|---|---|
| Baseline | … | … | … | … | … |
| Rollout start | … | … | … | … | … |
| Stuck | … | … | … | … | … |
| Containment | … | … | … | … | … |
| Recovery | … | … | … | … | … |
| Verified | … | … | … | … | … |

### 14.2. Completion Criteria

- Distinguish at least one scheduler/capacity failure and one readiness/runtime failure.
- Point to specific events/conditions/logs proving the cause.
- Explain the impact of `maxSurge`/`maxUnavailable` on the rollout.
- Choose a remediation that does not cause unexpected loss of availability or data.
- Verify new Pods are Ready/Available and the runtime release is correct.
- Explain why `ProgressDeadlineExceeded` does not trigger automatic rollback.
- Record decisions and results following the runbook.

## 15. Checklist Before Resuming a Rollout

- [ ] Deployment desired/updated/ready/available replicas have been reconciled.
- [ ] New and old ReplicaSets are identified with exact revisions/image digests.
- [ ] Pending/NotReady/CrashLoop Pods are classified by events and logs.
- [ ] Node allocatable capacity and requests are sufficient for the next batch.
- [ ] ResourceQuota/LimitRange still have headroom.
- [ ] Affinity, taints, topology spread, and Pod limits have been checked.
- [ ] CNI/IPAM, subnet IPs, and volume attach capacity are sufficient.
- [ ] Image pull, registry auth, ConfigMap/Secret, and admission policies pass.
- [ ] Startup/readiness/liveness probes match the contract and timings.
- [ ] `minReadySeconds`/`progressDeadlineSeconds` align with measured data.
- [ ] HPA/autoscaler is not competing for writes or blocked by max/quota.
- [ ] Database/schema/config are compatible with currently serving versions.
- [ ] Load balancer health and synthetic/business tests pass.
- [ ] SLOs, dependencies, queues, and retries are stable across the bake window.
- [ ] Rollback/roll-forward has been evaluated for compatibility.
- [ ] Release owner recorded evidence before allowing the next batch.

**Operational principle:** a rollout only progresses when new Pods/instances are allocated, reach ready state, and are verified at runtime. Use scheduler events to diagnose capacity, probes/logs to diagnose the new version, and then re-check SLOs and dependencies after remediation. `ProgressDeadlineExceeded` is a signal to investigate; it does not self-heal or roll back on the operator's behalf.
