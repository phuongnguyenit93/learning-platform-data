# Declarative Model vs. Imperative Command-Sequence Model

## Context: Orchestration Needs State Management

In a cluster, an application typically consists of multiple components running across multiple machines: Pods holding containers, Deployments managing replica counts, Services providing stable access endpoints, along with configuration and storage resources. These components may be created, modified, or fail at different times. Cluster operations therefore need a way to describe what must exist and a way to drive actual state closer to that target.

Two common approaches are **imperative** and **declarative**. Both can be used with Kubernetes. The difference lies in how operators express intent and how much work the orchestration system takes on.

## The Imperative Model

With the imperative model, operators instruct the system to perform specific actions one by one. Each command typically describes a runtime operation, such as creating a Deployment, changing replica counts, updating an image, or deleting a resource.

For example, the following commands create a Deployment and then scale the desired Pod count to four:

```bash
kubectl create deployment web --image=nginx:1.27
kubectl scale deployment web --replicas=4
kubectl get deployment web
```

The operator decides the sequence of operations. If a workflow must create a Deployment, scale replicas, and then change the image, the command sequence or script must express those steps. Tools execute the requested actions; the operator or pipeline is responsible for deciding the next step based on the outcome.

This model is useful for quick actions, handling a specific incident, experimenting in a development environment, or performing a diagnostic step. Commands like `kubectl scale` are also handy for adjusting replicas immediately during an operational emergency.

However, imperative command sequences can depend on the cluster's current state. A `create` command can fail if the resource already exists; a script may need to inspect the previous step's result before running the next. If changes are applied directly to the cluster without being saved in configuration or version control, the team will have difficulty knowing which state is intentional and reproducing the environment accurately.

That does not mean every imperative command lacks idempotency. For instance, setting replicas to a specific value can produce the same result when run multiple times. **Idempotency is a property of an operation**, not exclusive to one model. Still, imperative sequences require the workflow author to manage ordering, preconditions, and appropriate recovery steps.

## The Declarative Model

With the declarative model, operators describe the **desired state** of resources. They declare what resource kinds the cluster needs, their names, images, replica counts, and related attributes. Controllers in the orchestration system observe actual state, compare it against desired state, and perform whatever actions are needed to bring the two closer together.

For example, the following manifest declares a Deployment named `web` with three Pods running image `nginx:1.27`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
```

Saving this content to `deployment.yaml` lets you diff and apply the configuration:

```bash
kubectl diff -f deployment.yaml
kubectl apply -f deployment.yaml
kubectl rollout status deployment/web
```

The manifest clearly states **the target outcome**, without listing internal steps to create and maintain three Pods. Operators do not need to write commands to create each Pod, watch every Pod, and replace deleted Pods manually. The Deployment controller orchestrates the ReplicaSet and Pod lifecycles to maintain the declared replica count.

In Kubernetes, an object's `spec` field typically holds the desired configuration. Its `status` field reflects what the system observes, such as the number of ready replicas. Operators update `spec`; controllers and related components work continuously so `status` converges toward the target in `spec`.

## State Reconciliation Loop

At the heart of the declarative model is the **reconciliation loop**. A controller typically runs through the following general cycle:

1. **Observe:** read resources and current state from the cluster API.
2. **Compare:** check current state against desired state.
3. **Compute actions:** identify the discrepancy to address.
4. **Execute:** create, update, or delete relevant resources to narrow the gap.
5. **Repeat:** continue observing and reconciling, even after taking action on the previous pass.

For example, a Deployment declares `replicas: 3`, yet only two Pods remain healthy. The Deployment controller sees that the current Pod count is below target and requests a replacement Pod through the ReplicaSet. The scheduler finds a suitable node for the unscheduled Pod; kubelet on the chosen node works with the container runtime to start the container. Once the Pod passes readiness checks, the Deployment's status updates accordingly.

If a person or process deletes a Pod managed by a Deployment, the controller can create another Pod to restore the desired count. This is the basis for workload-level self-healing. If the cluster lacks a node with sufficient resources or the image cannot be pulled, the controller may keep retrying reconciliation while the goal remains unmet. Therefore, declarative state does not guarantee every request completes instantaneously; it provides a target that orchestration components continuously strive to reach.

This process typically exhibits **eventual convergence**. There is latency between when an operator submits configuration, when the API persists the change, and when controllers finish acting. During that window, observed state may not yet match desired state. Inspecting `status`, events, and logs reveals whether the process is progressing or blocked by some condition.

## Comparing the Two Approaches

| Aspect | Imperative | Declarative |
|---|---|---|
| Expression | States actions to execute | States target state to achieve |
| Orchestration responsibility | Operator or script sequences the steps | Controllers continuously reconcile and execute needed steps |
| Primary artifact | Commands and execution order | Manifests and desired state |
| Response to drift | Requires running additional commands or script logic | Controllers detect drift during reconciliation loops |
| Reviewability | Relies on command history and saved scripts | Manifests can be inspected, reviewed, and version-controlled |
| Best-fit scenarios | Quick actions, experimentation, diagnostics, or direct intervention | Managing stable, repeatable workloads and syncing configuration across clusters |

The key difference is where operational intent lives. In imperative workflows, intent is typically embodied in the actions that were run. In declarative workflows, intent is explicitly recorded in desired-state configuration and can be reapplied to restore state.

## How a Declarative Change Unfolds

Suppose an application needs to scale from three to five Pods. The operator edits the manifest, changing `spec.replicas` from `3` to `5`, and reapplies it:

```yaml
spec:
  replicas: 5
```

After the API server accepts the update, the Deployment controller observes the new target. It updates the ReplicaSet to maintain five Pods. The scheduler handles unscheduled Pods; kubelet on suitable nodes creates and monitors containers. The Deployment controller continues tracking ready Pods and updating rollout status.

If the team needs to upgrade the application version, they update the `image` field in the manifest, for instance from `nginx:1.27` to a tested version. When the configuration is applied, the Deployment controller orchestrates the rollout according to the Deployment's declared strategy. With RollingUpdate, new-version Pods are created and checked for readiness per the rollout policy; old Pods are gradually replaced within update limits. Operators track progress using `kubectl rollout status deployment/web`.

Throughout the process, operators describe the target version and scale. Kubernetes determines the concrete steps to reach that state based on controllers, the scheduler, rollout settings, and available cluster resources.

## Combining Imperative and Declarative in Operations

Both models can coexist in one workflow. A team can use manifests for long-term configuration management while using imperative commands for inspection or temporary incident handling. For example:

```bash
# Check workload status
kubectl get deployment web
kubectl describe deployment web

# View Pods created by the workload
kubectl get pods -l app=web -o wide

# Monitor rollout after updating the manifest
kubectl rollout status deployment/web
```

In production environments, manifests are typically stored in version control. Changes go through review and deployment pipelines; a deployment tool or GitOps controller applies approved configuration to the cluster. This creates an audit trail, supports configuration rollback, and lets multiple environments share a controlled configuration source.

Imperative commands remain helpful for deliberate actions, yet changing a field managed by a manifest or GitOps causes the source configuration to diverge from actual state. On the next apply, the system may revert that field back to the value in the manifest. After a temporary adjustment, the operations team should explicitly decide whether to update the source configuration or revert the cluster back to the declared configuration.

## Practical Considerations When Using the Declarative Model

- **Declaring state does not mean immediate completion:** `kubectl apply` confirms the request was sent and handled by the API; inspect rollout status, Pods, and events to verify whether the workload is ready.
- **Manage the configuration source:** storing manifests in version control, reviewing changes, and pinning image versions support reproducibility and traceability of desired state.
- **Avoid multiple actors managing the same field:** if scripts, operators, and controllers repeatedly write to the same field, configuration can oscillate or ownership can become unclear. With Server-Side Apply, Kubernetes tracks field ownership; teams still need clear ownership rules.
- **Understand deletion behavior:** removing a resource from a manifest file does not automatically mean `kubectl apply` deletes that resource from the cluster. Cleaning up unreferenced resources requires explicit pruning configuration or a lifecycle management tool that supports it.
- **Declare all required operational conditions:** replica counts, probes, resource limits, update policies, and storage configuration directly affect workload durability. Declaring only image and replicas may be insufficient for a production service.
- **Monitor reasons for non-convergence:** insufficient CPU or memory, unready nodes, image pull errors, incorrect access permissions, or unmountable volumes can all keep actual state from reaching the target.

## Choosing the Right Model

Imperative suits single ad-hoc actions, exploratory tasks, or controlled interventions during diagnostics. Declarative suits describing and maintaining workload state across deployments, nodes, or environments. For long-lived Kubernetes clusters, version-controlled declarative configuration provides a solid foundation for consistency; imperative commands support inspection and targeted troubleshooting.

When choosing, determine who is responsible for maintaining state after the action. If a command changes the cluster at a point in time, decide whether that change should be recorded in the source configuration or overwritten by the next reconciliation pass. When manifests describe the target state, ensure monitoring is in place to detect when the cluster fails to converge and identify why.

In container orchestration, declarative thinking connects directly to core cluster capabilities: the scheduler places workloads, controllers maintain Pod counts and lifecycles, Services support discovery and access, storage controllers handle volume requests, and rollout and self-healing mechanisms keep applications running as actual state shifts. Understanding both models explains why Kubernetes centers on desired state and why observing actual state remains essential in operations.
