# Generating Load and Monitoring Application and Cluster Capacity Scaling

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, Kubernetes can scale up application Pods as load increases and pair with node-scaling mechanisms to add cluster capacity. These two mechanisms operate at different layers: HorizontalPodAutoscaler (HPA) adjusts workload replica counts; Cluster Autoscaler or a provider equivalent adjusts node counts when Pods cannot be scheduled due to resource shortages.

This hands-on exercise deploys a CPU-consuming sample application, generates controlled load, watches HPA scale replicas up, and monitors Pod scheduling and node capacity. Learners also stop the load to observe scale-down, inspect metrics, and analyze scenarios where HPA adds Pods yet the cluster does not add nodes.

## 1. Exercise Objectives

After this exercise, learners will be able to:

- Verify whether the cluster provides the Resource Metrics API for HPA.
- Deploy a workload with explicit CPU requests and an internal Service.
- Configure an HPA based on CPU utilization with a target threshold.
- Generate test load and observe replica counts change.
- Read CPU requests, usage, desired replicas, current replicas, and Pod readiness.
- Distinguish application scaling from node capacity scaling.
- Recognize Pending Pods caused by capacity shortages and understand when a node autoscaler can add nodes.
- Observe scale-down after load drops and evaluate system stability.
- Collect evidence, diagnose errors, and clean up resources afterward.

## 2. Lab Context and Architecture

The lab uses a sample PHP/Apache Deployment, a ClusterIP Service, and an HPA. The sample app is designed to consume CPU when receiving requests, allowing HPA observation without writing a custom app.

~~~~mermaid
flowchart TD
    L[Load generator] --> S[ClusterIP Service]
    S --> P1[Application Pod 1]
    S --> P2[Application Pod 2]
    S --> P3[Application Pod N]
    M[Metrics Server] --> H[HorizontalPodAutoscaler]
    H --> D[Deployment scale target]
    D --> P1
    D --> P2
    D --> P3
    P1 --> N[Worker nodes]
    P2 --> N
    P3 --> N
    N --> C[Cluster Autoscaler / node autoscaling]
    C --> N2[Additional node when capacity is insufficient]
~~~~

HPA reads metrics and updates the replica count on the Deployment's scale subresource. The Deployment controller creates or deletes Pods to reach that replica count. The scheduler places Pods onto suitable nodes. If Pods remain Pending due to insufficient CPU/memory requests and a node autoscaler is configured, it can provision additional suitable nodes.

## 3. Distinguishing the Two Scaling Layers

| Mechanism | Target Modified | Primary Signal | Outcome |
|---|---|---|---|
| HPA | Replica count of Deployment/StatefulSet | CPU, memory, or custom/external metrics | Adds or removes Pods |
| Cluster Autoscaler | Number of nodes in a node group | Unschedulable Pods due to insufficient resources or matching constraints | Adds or removes nodes |
| Cloud provider node autoscaling | Node pool or compute capacity | Provider-specific policies and signals | Provisions or reclaims machines |

HPA does not create nodes. A node autoscaler does not directly decide how many replicas an application needs. The two mechanisms cooperate while having separate configurations, limits, and latencies.

High node CPU does not automatically force Cluster Autoscaler to add nodes. It typically needs to observe Pods that cannot be scheduled due to requests and constraints. Conversely, HPA may raise replicas while all new Pods stay Pending if the node pool runs out of capacity or no node satisfies affinity/taints/zones.

## 4. Prerequisites and Preparation

Practice inside a sandbox cluster or dedicated namespace. Never generate test load against production.

Requirements:

- Permissions to create Namespaces, Deployments, Services, and HPAs.
- Permissions to read Pods, Nodes, Events, and metrics.
- At least one schedulable worker node in the cluster.
- Container registry access to pull `registry.k8s.io/hpa-example`.
- Working Resource Metrics API, usually provided by Metrics Server or an equivalent integration.
- To observe node scale-up, the cluster must have Cluster Autoscaler/Karpenter or a node autoscaling mechanism configured by an administrator, with room below the node pool's max limit.
- Sufficient quota and capacity to run the test workload.

Verify context and versions:

~~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get namespaces
~~~~

Confirm the context points to a lab cluster before creating resources. If the context is wrong or cluster ownership is unclear, stop and verify with an administrator.

## 5. Checking the Resource Metrics API

HPA needs metrics to compute CPU utilization. Check the API and `top` command:

~~~~bash
kubectl get apiservices v1beta1.metrics.k8s.io
kubectl top nodes
~~~~

If the APIService is unavailable or `kubectl top` returns an error, HPA CPU may display `unknown` and fail to scale on metrics. Inspect Metrics Server or the equivalent metrics service, kubelet access, TLS, networking, and metrics Pod status.

Do not install an arbitrary Metrics Server manifest into a shared cluster. Installation method and flags depend on the Kubernetes distribution, networking, and security policies. Use the mechanism supported by the cluster administration team.

## 6. Creating the Lab Namespace

Create a dedicated namespace to group resources and clean up after the exercise:

~~~~bash
kubectl create namespace scaling-lab
kubectl get namespace scaling-lab
~~~~

If the namespace already exists, verify it is your lab environment before continuing. Do not delete a namespace containing someone else's resources.

## 7. Deploying the Sample Application and Service

Create `scaling-lab.yaml` from the following manifest:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: scaling-lab
  labels:
    app: php-apache
spec:
  replicas: 1
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: scaling-lab
spec:
  selector:
    app: php-apache
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~~

Apply and inspect:

~~~~bash
kubectl apply -f scaling-lab.yaml
kubectl rollout status deployment/php-apache -n scaling-lab
kubectl get deployment,service,pods -n scaling-lab -o wide
~~~~

Wait for the Pod to be Ready before creating the HPA. If the Pod fails to start, check image pull, events, resource quotas, and node conditions.

## 8. Why Must CPU Requests Be Declared?

HPA CPU utilization computes average CPU usage relative to the container's CPU request. If a container does not declare a CPU request, HPA cannot compute percentage utilization this way for that container.

With a `200m` CPU request:

- `100m` CPU usage equals roughly 50% utilization.
- `200m` CPU usage equals roughly 100% utilization.
- `300m` CPU usage equals roughly 150% utilization.

CPU requests are the basis the scheduler uses to place Pods and also the denominator for HPA CPU utilization. CPU limits cap the maximum CPU a container can use; throttling from limits can affect throughput and load test results.

Do not set requests arbitrarily just to make HPA scale faster. Requests should reflect real demand and be tuned using measurements.

## 9. Creating an HPA Based on CPU Utilization

Create an HPA using `autoscaling/v2`:

~~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: scaling-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 1
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 60
~~~~

Save this into the same file or `hpa.yaml` and apply it:

~~~~bash
kubectl apply -f hpa.yaml
kubectl get hpa -n scaling-lab
kubectl describe hpa php-apache -n scaling-lab
~~~~

Field meanings:

- `minReplicas`: minimum number of Pods.
- `maxReplicas`: maximum number of Pods HPA is permitted to request.
- `averageUtilization`: target average CPU usage equal to 50% of the CPU request.
- `stabilizationWindowSeconds`: stabilizes scale-down decisions for 60 seconds to reduce oscillation during brief load fluctuations.

HPA does not necessarily change replicas on every metric spike above target. The algorithm applies tolerance, stabilization, scale-rate limits, metric availability, and rollout status. Watch `desiredReplicas`, `currentReplicas`, and events rather than expecting instantaneous reactions.

## 10. Recording a Baseline Before Load Generation

Before generating load, capture initial metrics:

~~~~bash
kubectl get hpa php-apache -n scaling-lab
kubectl top pods -n scaling-lab
kubectl top nodes
kubectl get deployment php-apache -n scaling-lab
kubectl get pods -n scaling-lab -o wide
~~~~

Record:

- Pod CPU usage.
- CPU request and limit.
- HPA current metric and target.
- Desired/current/ready replicas.
- Node hosting the Pod.
- Node CPU/memory usage and allocatable capacity.

Metrics can take some time to appear after a Pod starts. If values show `unknown`, check the Metrics API before generating load.

## 11. Generating Test Load

Open a separate terminal and run a load generator. The command below sends continuous requests to the Service in the lab namespace:

~~~~bash
kubectl run load-generator \
  --namespace=scaling-lab \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- /bin/sh -c \
  'while true; do wget -q -O- http://php-apache.scaling-lab.svc.cluster.local >/dev/null; done'
~~~~

Check the load generator:

~~~~bash
kubectl get pod load-generator -n scaling-lab -o wide
kubectl logs load-generator -n scaling-lab
~~~~

The sample app consumes CPU while processing requests. If one client does not generate enough load on your cluster, you can create one or two additional load generators with distinct names in the same namespace. Increase load incrementally and monitor resources; do not spawn unbounded loops of many processes on a single node.

## 12. Observing HPA Scale-Out

In another terminal, watch the HPA:

~~~~bash
kubectl get hpa php-apache -n scaling-lab --watch
~~~~

Watch Deployment and Pods:

~~~~bash
kubectl get deployment,pods -n scaling-lab --watch
~~~~

Monitor usage:

~~~~bash
kubectl top pods -n scaling-lab
kubectl top nodes
~~~~

Record the timestamps when:

1. CPU usage exceeds the target.
2. HPA computes `desiredReplicas` greater than `currentReplicas`.
3. Deployment controller creates additional Pods.
4. Scheduler assigns Pods to nodes.
5. Pods pull images, start, and become Ready.
6. Service gains the corresponding endpoints.

If desired replicas rise while ready replicas do not, check for Pending Pods, image pulls, startup, readiness, and node capacity.

## 13. Understanding How HPA Calculates Replicas

For CPU utilization metrics, the general formula is:

\[
R_{desired} =
\left\lceil R_{current}
\times \frac{M_{current}}{M_{target}} \right\rceil
\]

Where:

- `R_current` is the current replica count.
- `M_current` is the observed average metric.
- `M_target` is the target metric.

For example, with 2 replicas, 120% average CPU utilization, and a 50% target:

\[
R_{desired} = \lceil 2 \times 120/50 \rceil = 5
\]

This is a directional calculation. HPA also applies tolerance, min/max bounds, behavior policies, stabilization, and handling for missing metrics or unready Pods. Therefore, actual replica counts may differ from the simple formula result.

## 14. Observing Pod Scheduling and Node Capacity

When HPA creates additional Pods, the scheduler selects nodes based on requests, allocatable resources, taints/tolerations, affinity, topology spread, volume topology, and other constraints.

Monitor:

~~~~bash
kubectl get pods -n scaling-lab -o wide
kubectl get nodes -o wide
kubectl describe nodes
kubectl get events -n scaling-lab --sort-by=.lastTimestamp
~~~~

If a Pod stays Pending, read Events in `kubectl describe pod`. Common messages:

- `Insufficient cpu`: total CPU requests cannot fit on any eligible node.
- `Insufficient memory`: insufficient allocatable memory.
- `node(s) had untolerated taint`: Pod does not tolerate a node taint.
- `node affinity/selector mismatch`: no node satisfies labels/affinity.
- `volume node affinity conflict`: PV topology constraint does not match.
- `Too many pods`: node reached its Pod count limit.

A Pending Pod does not always mean CPU or memory exhaustion. Read the reason recorded by the scheduler in events.

## 15. Observing Node Autoscaling

If the cluster has Cluster Autoscaler or an equivalent node autoscaler, monitor node count and events when Pods become unschedulable:

~~~~bash
kubectl get nodes --watch
kubectl get pods -n scaling-lab -o wide --watch
kubectl get events -A --sort-by=.lastTimestamp
~~~~

A node autoscaler can add nodes when:

- Pods are Pending due to insufficient resources or scheduling constraints.
- A node group can provision a node meeting the Pod's requirements.
- The node pool has not reached its max size.
- Cloud quotas, subnet IPs, and provider limits permit.
- The Pod is not excluded from scale-up decisions by autoscaler policy or configuration.

Once a new node registers, wait for the Node to become Ready and for CNI/CSI and system DaemonSets to initialize; only then can the scheduler place Pods onto that node.

If all Pods fit onto existing nodes, the node autoscaler may not scale because the cluster still has capacity. This is not an error. A node autoscaler does not add nodes purely because CPU usage is high if no Pods are unschedulable according to its criteria.

Local clusters such as `kind` or `minikube` generally do not include automatic node autoscalers in their default configuration. In such environments, complete the HPA portion and note explicitly that node scale-up is not provided in the lab.

## 16. Calculating Capacity Using Requests and Allocatable

The scheduler places Pods according to resource requests, not merely instantaneous CPU usage. For example:

| Component | CPU requests |
|---|---:|
| Node allocatable | 4 CPU |
| Already scheduled System/DaemonSets | 600m |
| Existing workloads | 2,400m |
| Remaining request capacity | 1,000m |

If each new Pod requests `200m` CPU, the node has remaining request capacity for at most five such Pods on CPU. Actual capacity also depends on memory, Pod count, taints, affinity, topology, and other resources.

Do not substitute total CPU usage from `kubectl top` for request calculations when predicting scheduler behavior. Remember too that node allocatable has already subtracted resources reserved for system daemons per node configuration.

## 17. Testing When HPA Adds Pods Without Nodes Increasing

This scenario is critical for understanding the boundary between the two autoscaling layers.

Observe when:

- HPA `desiredReplicas` is greater than `currentReplicas`.
- One or more Pods are Pending.
- Node count does not change.

Investigate in order:

1. Read the Pending Pod's events to identify the scheduler's reason.
2. Check whether the node group is attached to a node autoscaler.
3. Check node pool max size and min size.
4. Check cloud quotas, subnet/IP availability, and autoscaler IAM permissions.
5. Check whether Pod requests fit the instance types the node pool can create.
6. Check taints, nodeSelector, affinity, topology spread, and volume constraints.
7. Check autoscaler logs/events via cluster dashboards or operational tooling.

Do not lower requests or delete scheduling constraints just to force Pods to schedule if those values reflect real requirements. Adjust configuration only after understanding the root cause and verifying impact.

## 18. Observing Scale-Down After Stopping Load

Return to the load generator terminal and delete the Pod:

~~~~bash
kubectl delete pod load-generator -n scaling-lab
~~~~

Monitor:

~~~~bash
kubectl get hpa php-apache -n scaling-lab --watch
kubectl get deployment,pods -n scaling-lab --watch
kubectl top pods -n scaling-lab
~~~~

HPA will observe CPU dropping and can lower desired replicas after the stabilization window. Replica reduction does not necessarily happen the moment the load generator stops.

If a node autoscaler is configured, it can scale down surplus nodes after Pods have been safely moved and scale-down conditions are met. PDBs, local storage, unmovable Pods, node utilization, scale-down delays, and min size can prevent or delay node removal.

## 19. Reading HPA Status Fields

Fields commonly monitored:

| Field | Meaning |
|---|---|
| TARGETS | Current metric compared to target, e.g., `120%/50%` |
| MINPODS/MAXPODS | Replica bounds |
| REPLICAS | Current replica count |
| DESIRED | Replica count HPA wants to reach |
| AbleToScale | Whether HPA can perform scaling in its current state |
| ScalingActive | Whether metrics are valid and HPA is actively calculating scale |
| ScalingLimited | Whether desired replicas are capped by min/max or policy |

Use `kubectl describe hpa` to inspect Conditions, Events, and metrics. If HPA reports `unknown`, do not guess thresholds or tweak `maxReplicas` before fixing metrics.

## 20. Experimenting with Targets and Limits

In the lab environment, try adjusting:

- `averageUtilization` from 50 down to 30 to make HPA more sensitive to CPU.
- `maxReplicas` from 10 down to 4 to observe scale-out capping.
- `stabilizationWindowSeconds` under `scaleDown` to compare scale-in timing.

Edit the manifest and reapply. Record desired/current/ready replicas and reaction times.

Do not change CPU requests at the same time as the target if your goal is comparing one variable. CPU requests affect both scheduler capacity and the utilization denominator; changing both complicates analysis.

## 21. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| HPA TARGETS shows `unknown` | Metrics API not ready or missing CPU request | `kubectl top`, APIService, describe HPA |
| HPA does not scale under load | CPU below target, app not consuming CPU, broken metrics, or HPA limited | `top pods`, HPA conditions/events |
| Desired increases but Pods stay Pending | Insufficient request capacity or unmet constraints | describe Pod, node allocatable, events |
| Pod ImagePullBackOff | Registry/network/credentials or invalid image reference | describe Pod, image pull events |
| Pod Running but not Ready | Readiness probe or application not ready yet | describe Pod, logs |
| New nodes do not appear | No node autoscaler, node pool at max, quota, or misconfiguration | node pool/provider dashboard, autoscaler logs |
| New node Ready yet Pods stay Pending | Taints, affinity, topology, Pod limit, or mismatched resources | describe Pod and Node |
| Slow scale-down | Stabilization, HPA behavior, or node scale-down delay | describe HPA, autoscaler status |
| Nodes do not scale down | PDB, local storage, unmovable Pods, or min node size | autoscaler events and Pod placement |
| High CPU usage yet low throughput | CPU limit throttling or dependency bottleneck | container metrics, throttling, app metrics |

Quick investigation commands:

~~~~bash
kubectl describe hpa php-apache -n scaling-lab
kubectl describe deployment php-apache -n scaling-lab
kubectl get pods -n scaling-lab -o wide
kubectl describe pod <pending-pod> -n scaling-lab
kubectl describe node <node-name>
kubectl get events -A --sort-by=.lastTimestamp
kubectl top pods -n scaling-lab
kubectl top nodes
~~~~

## 22. Recording Practice Results

Fill in the observed values in the table:

| Time Point | CPU usage/target | HPA current/desired | Ready replicas | Pending Pods | Node count |
|---|---|---:|---:|---:|---:|
| Baseline | | | | | |
| After load starts | | | | | |
| Sustained high load | | | | | |
| After stopping load | | | | | |
| After scale-down | | | | | |

Answer:

1. At what metric level did HPA begin scaling out?
2. Did desired replicas immediately match Ready Pods? Why or why not?
3. Which nodes were the new Pods scheduled onto?
4. Were any Pods Pending? What cause did events report?
5. Did node count change? Does the cluster have a node autoscaler?
6. After stopping load, how long did it take for HPA to reduce replicas?
7. How do CPU requests affect both HPA calculations and scheduling?
8. If `maxReplicas` is raised, what can happen to node capacity and dependencies?
9. How does Metrics Server differ from Prometheus/custom metrics adapters?
10. Which additional metrics should be monitored to scale on queue depth or request rate?

## 23. Acceptance Criteria

Complete the exercise when you have the following evidence:

- Namespace `scaling-lab` is created.
- Deployment and Service operate and Pods are Ready.
- Resource Metrics API returns metrics for Pods and Nodes.
- HPA displays current CPU metric and target.
- Load generator generates requests to the Service.
- HPA raises desired replicas when CPU exceeds target and Deployment creates additional Pods.
- Learner observes Pods getting scheduled and transitioning to Ready.
- Learner can explain that a node autoscaler adds nodes only when unschedulable Pods exist and node pool conditions allow.
- After load stops, HPA scales down according to stabilization/behavior.
- Results table, answers, and causes of any Pending/Unknown states encountered are documented.
- Lab resources are cleaned up upon completion.

If the environment lacks a node autoscaler, state that condition clearly. The HPA portion can still be accepted independently; do not claim node autoscaling worked when node count did not change.

## 24. Cleaning Up Resources

After saving your results, delete the lab namespace:

~~~~bash
kubectl delete namespace scaling-lab
~~~~

Wait for the namespace to terminate and verify resources have been removed:

~~~~bash
kubectl get namespace scaling-lab
kubectl get pods -A
~~~~

If the namespace stays Terminating for a long time, check finalizers and remaining resources before acting. Do not strip finalizers mechanically.

## 25. Key Takeaways

- HPA adjusts Pod counts based on metrics; a node autoscaler adjusts node counts.
- HPA CPU utilization depends on CPU requests; missing requests can prevent metric calculation.
- Metrics Server provides the Resource Metrics API for CPU/memory; custom metrics require appropriate adapters and metric sources.
- The scheduler places Pods based on requests and constraints, not solely instantaneous CPU usage.
- HPA can raise desired replicas while Pods remain Pending if the cluster lacks capacity.
- Node autoscalers require unschedulable Pods, a matching node group, quotas, and permissible scale limits.
- Pod Ready count, Deployment replicas, and node count are distinct signals that must be observed together.
- Scale-down uses stabilization and safety checks; nodes are not necessarily removed the moment load drops.
- CPU requests, limits, throttling, replica counts, and dependency capacity jointly affect load test results.
- Good practice requires a baseline, controlled load, measurements, acceptance criteria, and cleanup.

By monitoring HPA, Pod scheduling, and node capacity together, operators can determine whether an application lacks replicas, the cluster lacks resources, or a dependency has hit its limit. This forms the basis for choosing the right scaling action and avoiding unnecessary resource expansion.
