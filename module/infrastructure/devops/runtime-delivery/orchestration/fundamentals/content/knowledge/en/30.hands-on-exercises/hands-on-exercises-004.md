# Testing Scheduling Behavior When Resource Demands and Placement Constraints Change

This hands-on exercise helps you observe how Kubernetes selects a node for a Pod when resource requests or placement conditions change. You will create a small workload, read the scheduler's status and events, intentionally create an unschedulable Pod, and then adjust the configuration so the Pod gets placed onto a suitable node.

In the container orchestration module, the scheduler is the component that turns desired state into a concrete running location. The scheduler evaluates Pod requests, remaining allocatable resources on each node, and constraints such as node selectors, node affinity, taints, and tolerations. Outcomes must be verified using Pod status alongside events recorded by Kubernetes.

## Objectives

After this exercise, you will be able to:

- Distinguish requests and limits when the scheduler evaluates Pod placement feasibility.
- Recognize Pods in Pending state caused by insufficient CPU/memory or placement constraints.
- Use nodeSelector and node affinity to restrict or prefer nodes.
- Use taints and tolerations to control which workloads are permitted to run on a node.
- Read FailedScheduling events and identify appropriate configuration changes.
- Restore the lab configuration and explain why a Pod was or was not scheduled.

## Environment Preparation

You need a Kubernetes cluster with at least one node capable of running workloads, `kubectl` connected to the cluster, and permissions to create Namespaces and Deployments. The steps for labeling nodes and adding taints require Node update permissions; if your learning account lacks these permissions, ask an administrator to run the commands on the lab node.

If you want to test Pod distribution across multiple nodes, use a cluster with two or more worker nodes. The exercise can still be completed on a single node for the request, nodeSelector, and taint/toleration sections.

The image `registry.k8s.io/pause:3.10` is used because the workload does not require an application or network ports. If the cluster only allows images from an internal registry, substitute an approved minimal image.

### 1. Observing Node Resources and Labels

List nodes:

```bash
kubectl get nodes -o wide
```

View allocatable CPU and memory on each node:

```bash
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU_ALLOCATABLE:.status.allocatable.cpu,MEMORY_ALLOCATABLE:.status.allocatable.memory
```

Select a node capable of running workloads and inspect its details:

```bash
kubectl describe node <worker-node>
```

Under `Allocatable`, you see the resource limits Kubernetes can allocate to Pods. The `Allocated resources` section shows the sum of requests and limits of Pods already placed on the node. The scheduler evaluates remaining satisfiable requests per individual node; it does not sum idle CPU across multiple nodes to place one large Pod across the cluster. A Pod must fit on a single node.

Check the `Taints` section in the `describe` output. Select a lab node that can accept test workloads and has no unexpected taints. Record its initial labels and taints so you can accurately restore the state after the lesson.

View existing labels:

```bash
kubectl get nodes --show-labels
```

Create a dedicated namespace for the exercise:

```bash
kubectl create namespace scheduling-lab
```

## Exercise 1: Create a Baseline Workload and Confirm Scheduling

Create a Deployment with small requests so it can be placed onto the lab node. Save the following content to `scheduler-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scheduler-demo
  namespace: scheduling-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: scheduler-demo
  template:
    metadata:
      labels:
        app: scheduler-demo
    spec:
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
```

Apply and watch the Pod:

```bash
kubectl apply -f scheduler-demo.yaml
kubectl get pods -n scheduling-lab -o wide
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
```

A Pod in Running state indicates the scheduler found a node satisfying the requests and current constraints. Record the node name in the `NODE` column.

Inspect Pod information and events:

```bash
kubectl describe pod -n scheduling-lab -l app=scheduler-demo
kubectl get events -n scheduling-lab --sort-by=.lastTimestamp
```

In the Pod's `Events` section, locate the `Scheduled` event. Record the chosen node and any warnings if present.

## Exercise 2: Change Requests to Test Scheduling Feasibility

Requests are the primary input the scheduler uses to calculate Pod placement capacity. Limits govern maximum runtime usage; they do not replace requests in scheduling resource calculations when both are explicitly declared.

In some admission configurations, if only limits are declared and requests are omitted, Kubernetes may default requests to equal limits. Therefore, this lab always declares both explicitly so observed outcomes do not depend on cluster defaults.

### 2.1. Change Limits While Keeping Requests Unchanged

Run the following command to raise the CPU limit to 2 CPUs while keeping the CPU request at 100m:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=64Mi --limits=cpu=2,memory=128Mi
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

Observe the new Pod. With the request still at 100m, the scheduler only counts this CPU request when evaluating placement feasibility. The 2 CPU limit is a runtime ceiling; it does not cause the scheduler to reserve 2 CPUs for the Pod.

### 2.2. Create an Insufficient CPU Scenario

Read the highest allocatable CPU value from your preparation step output. Pick a request at least 1 CPU higher than that maximum value. For example, if the largest node has 8 allocatable CPUs, use 9 CPUs. This creates a request that cannot fit on any node in the current cluster.

Update the request with your calculated value. The example below uses 9 CPUs for a cluster where every node has under 9 allocatable CPUs:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=9,memory=64Mi --limits=cpu=9,memory=128Mi
kubectl get pods -n scheduling-lab -o wide
```

The Deployment may keep the old Pod running while the replacement Pod remains Pending. Select the new Pending Pod and inspect the reason:

```bash
kubectl describe pod <pending-pod-name> -n scheduling-lab
kubectl get events -n scheduling-lab --sort-by=.lastTimestamp
```

Look for a `FailedScheduling` event with a message similar to `Insufficient cpu`. The scheduler evaluated the nodes and found none able to satisfy the Pod's request.

Restore the small requests so the Deployment completes its rollout:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=64Mi --limits=cpu=500m,memory=128Mi
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

**Extra practice:** Repeat the scenario with a memory request larger than the highest node allocatable memory. Read the events to distinguish `Insufficient memory` from `Insufficient cpu`. Then restore the memory request to 64Mi.

For example, if the node with the most allocatable memory has 32Gi, set the memory request above 32Gi (such as 33Gi) while keeping the CPU request small:

```bash
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=33Gi --limits=cpu=500m,memory=33Gi
kubectl describe pod <pending-pod-name> -n scheduling-lab
kubectl set resources deployment/scheduler-demo -n scheduling-lab --containers=pause --requests=cpu=100m,memory=64Mi --limits=cpu=500m,memory=128Mi
```

Replace 33Gi with a value larger than the maximum allocatable memory in your cluster.

Remember: requests represent the demand the scheduler uses for scheduling. Low actual utilization at inspection time does not make an oversized request valid. Conversely, a Pod may remain Pending even when a node has plenty of idle CPU if total requests have already consumed all allocatable capacity.

## Exercise 3: Use nodeSelector and Node Affinity

Requests state how much resource a Pod needs; placement constraints state where a Pod is allowed or preferred to run.

### 3.1. Label the Lab Node

Choose a node capable of running workloads. Apply the label `lab-zone=blue`:

```bash
kubectl label node <worker-node> lab-zone=blue --overwrite
kubectl get nodes -L lab-zone
```

Ensure only the target node carries the label `lab-zone=blue`. If multiple nodes share this label, the Pod may be placed on any node in the matching group. If the `lab-zone` label was already in use before the lab, record its previous value for later restoration or choose a distinct unused label key.

### 3.2. Test a Non-Matching Selector

Set nodeSelector to a value not present on any node:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":{"lab-zone":"green"}}}}}'
kubectl get pods -n scheduling-lab -o wide
```

The new Pod will remain Pending because no node has the label `lab-zone=green`. Inspect the Pod's events to find messages indicating nodes did not match the selector or node affinity.

Fix the selector to point to the lab node:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":{"lab-zone":"blue"}}}}}'
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

The new Pod is placed only on the node labeled `lab-zone=blue`. If that node lacks sufficient resources, the Pod stays Pending even if other nodes have available resources.

### 3.3. Read and Test Node Affinity

Node affinity lets you express placement conditions more flexibly than nodeSelector. Two common types are:

- `requiredDuringSchedulingIgnoredDuringExecution` is a hard requirement at scheduling time. If no node matches, the Pod stays Pending.
- `preferredDuringSchedulingIgnoredDuringExecution` is a soft preference. The scheduler tries to pick a matching node, but can still choose another node if necessary.

Example hard requirement selecting only nodes with `lab-zone=blue`:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab-zone
              operator: In
              values:
                - blue
```

Example preference for nodes in zone `zone-a`, with weight 80:

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

To test the hard requirement, add the `required...` example into the Deployment's `spec.template.spec` and apply it. To test the soft preference, remove the hard requirement and clear the `lab-zone=blue` nodeSelector so the scheduler can consider other nodes:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":null,"affinity":null}}}}'
```

Then place the `preferred...` example into `spec.template.spec` and apply the file. If the cluster does not have nodes labeled `topology.kubernetes.io/zone=zone-a`, the preferred example can still run on another node; this demonstrates soft preference behavior. With a hard requirement, if no node satisfies it, the Pod cannot be scheduled.

After editing `scheduler-demo.yaml`, apply the changes and observe the new Pod:

```bash
kubectl apply -f scheduler-demo.yaml
kubectl get pods -n scheduling-lab -o wide
```

## Exercise 4: Test Taints and Tolerations

Node labels help a Pod select a group of nodes. Taints place a barrier on a node: a Pod must carry a matching toleration for the scheduler to consider placing it on that node.

Before testing, pin the Deployment to the lab node and clear any leftover preferred/required affinity from the previous section:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":{"lab-zone":"blue"},"affinity":null}}}}'
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
```

Add the taint `dedicated=training:NoSchedule` to the lab node:

```bash
kubectl taint node <worker-node> dedicated=training:NoSchedule
kubectl describe node <worker-node>
```

Before adding it, verify the node does not already have a taint with the same key, value, and effect; if it does, do not add it again and record its initial state. The `NoSchedule` taint effect prevents new Pods without a matching toleration from being placed onto the node. It does not automatically evict already running Pods from the node.

The Deployment currently selects the node labeled `lab-zone=blue`, yet the running Pod was created before the taint was added and therefore remains on the node. Trigger a rollout to create a new Pod and observe the taint barrier:

```bash
kubectl rollout restart deployment/scheduler-demo -n scheduling-lab
kubectl get pods -n scheduling-lab -o wide
```

The new Pod will remain Pending while the old Pod may continue Running. Check the events of the new Pod:

```bash
kubectl describe pod <pending-pod-name> -n scheduling-lab
```

Add a toleration to the Pod template:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: training
    effect: NoSchedule
```

You can apply it via command:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"tolerations":[{"key":"dedicated","operator":"Equal","value":"training","effect":"NoSchedule"}]}}}}'
kubectl rollout status deployment/scheduler-demo -n scheduling-lab --timeout=90s
kubectl get pods -n scheduling-lab -o wide
```

When the toleration matches the taint, the scheduler can place the Pod onto the lab node if requests and all other conditions are satisfied. A toleration only permits a Pod to bypass a taint barrier; it does not force the Pod to run on that node. In this exercise, the `lab-zone=blue` nodeSelector restricts placement, while the toleration permits the Pod to run on the selected node.

## Exercise 5: Observe Pod Distribution Across Nodes

This section requires at least two nodes capable of running workloads. With multiple replicas, you can use topology spread constraints to request relatively even Pod distribution across topology domains, such as node hostnames.

Before testing, remove the nodeSelector and hard node affinity added earlier so Pods can consider other nodes. Keep the toleration if you are still using the lab taint:

```bash
kubectl patch deployment scheduler-demo -n scheduling-lab --type=merge -p '{"spec":{"template":{"spec":{"nodeSelector":null,"affinity":null}}}}'
```

Example configuration spreading by hostname:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: scheduler-demo
```

Add the configuration to `spec.template.spec`, then scale replicas to 3. Inspect the placement of each Pod:

```bash
kubectl apply -f scheduler-demo.yaml
kubectl scale deployment/scheduler-demo -n scheduling-lab --replicas=3
kubectl get pods -n scheduling-lab -o wide
kubectl get nodes -L kubernetes.io/hostname
```

With `ScheduleAnyway`, the scheduler prioritizes minimizing distribution skew but can still place Pods if ideal balance cannot be achieved. If changed to `DoNotSchedule`, the condition becomes a hard constraint: Pods may stay Pending when skew cannot be kept within `maxSkew`. Ensure the cluster has enough nodes and suitable topology domains before using a hard policy.

## Reading Results and Diagnostics

When a Pod is Pending, always inspect the Pod's own events before modifying configuration:

```bash
kubectl describe pod <pod-name> -n scheduling-lab
kubectl get events -n scheduling-lab --sort-by=.lastTimestamp
kubectl describe node <worker-node>
```

| Indicator in Status or Events | Common Cause | Troubleshooting Direction |
|---|---|---|
| `Insufficient cpu` | CPU request exceeds allocatable CPU remaining on nodes | Check Allocatable and Allocated resources; lower requests or add capacity |
| `Insufficient memory` | Memory request does not fit in remaining allocatable memory | Check Pod requests and total requests on nodes |
| Node selector or node affinity mismatch | Node labels do not satisfy required conditions | Check `kubectl get nodes --show-labels`, fix selector or affinity |
| Node has taint not tolerated by Pod | Pod lacks a matching toleration | Read node taints and add a toleration with matching key, value, and effect if permitted |
| Pod still Pending even though nodes have resources | Other constraints may apply such as taints, volumes, topology, node conditions, or Pod limits | Read all Events; check PVCs, affinity, topology, and node status |
| Pod scheduled but performance is poor | Requests/limits do not reflect runtime behavior | Monitor CPU throttling, memory, restarts, and application latency |

The scheduler evaluates requests together with scheduling conditions on each node. Point-in-time CPU or memory usage metrics are only runtime observations; they do not replace requests in scheduling decisions. When requests change, Pod placement feasibility and rollout outcomes can change as well.

## Reinforcement Exercises

Perform the following scenarios and save your results via screenshots or command output:

1. Set the CPU request to a value runnable on the lab node, then increase it above the highest allocatable value. Record the Pod status and FailedScheduling message.
2. Keep requests small and increase the CPU limit. Explain why the Pod is still scheduled.
3. Set nodeSelector to a nonexistent label, then fix it to the lab node's label. Compare the two outcomes.
4. Add a NoSchedule taint to the lab node, observe the Pod Pending, then add a toleration and verify the Pod is placed.
5. If your cluster has multiple nodes, enable topology spread constraints and compare replica placement against the unconstrained configuration.

Answer these questions:

- Why can a Pod requesting 5 CPUs remain Pending even when total idle CPU across the entire cluster exceeds 5 CPUs?
- When should you use nodeSelector versus node affinity?
- Does a toleration guarantee a Pod runs on the tainted node, or only allow the Pod to be considered?
- When changing a Deployment's requests, why might you see an old Pod Running alongside a new Pod Pending?
- Which events distinguish resource shortages from unsatisfied placement constraints?

An exercise meets requirements when you can explain the root cause from scheduler data, pinpoint the configuration responsible for that cause, and restore the workload to Running state.

## Environment Cleanup

Delete the namespace to clean up the Deployment and Pods:

```bash
kubectl delete namespace scheduling-lab
```

Remove the taint and label added to the lab node:

```bash
kubectl taint node <worker-node> dedicated=training:NoSchedule-
kubectl label node <worker-node> lab-zone-
```

If an administrator had already applied labels or taints to the node before this exercise, verify the original values and revert only the changes introduced by this exercise. Recheck:

- If `lab-zone` did not exist before the lab, remove the label with the command above. If it had a previous value, restore that value using `kubectl label node <worker-node> lab-zone=<old-value> --overwrite`.
- Only run the untaint command if this lab added the `dedicated=training:NoSchedule` taint. If that taint existed beforehand, leave it intact.

```bash
kubectl get nodes -L lab-zone
kubectl describe node <worker-node>
```

