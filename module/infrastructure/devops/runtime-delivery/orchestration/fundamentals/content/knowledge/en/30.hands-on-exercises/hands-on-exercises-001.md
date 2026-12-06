# Drawing the Cluster Model and Flow from Declaration to Workload Running on a Node

This hands-on exercise helps learners describe a Kubernetes cluster at an architectural level and trace the path of a workload from a manifest file to containers running on a node. Upon completion, you will be able to explain which component receives the request, which maintains the desired number of Pods, which selects the node, and which actually creates the container.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, the cluster is viewed as an orchestration system that continuously compares actual state with desired state. Operators declare workloads; control components coordinate to bring the cluster to that state while updating status so users can observe and troubleshoot.

## 1. Learning Outcomes

After this hands-on exercise, you will be able to:

- Draw a model consisting of the control plane, worker nodes, and the main components inside each area.
- Distinguish the roles of the API server, etcd, controller manager, scheduler, kubelet, and container runtime.
- Present the flow from `kubectl apply` through controllers and the scheduler to the kubelet and runtime.
- Use `kubectl` to observe a Deployment, ReplicaSet, Pod, assigned node, and container status.
- Explain why a Pod may be in `Pending`, `ContainerCreating`, `Running`, or `ImagePullBackOff` state.

## 2. Environment Preparation

You need a Kubernetes cluster with permissions to create a Namespace, Deployment, and Service; `kubectl` must already be configured to access the cluster. You can use a local learning cluster or a test cluster provided by your training organization. Do not run this exercise on a production cluster.

Verify connectivity and node resources:

```bash
kubectl cluster-info
kubectl get nodes -o wide
```

Record the number of nodes, node names, `Ready` status, and displayed Kubernetes version. If the command fails to connect, check the current context using `kubectl config current-context` and verify access permissions before continuing.

## 3. Part A — Drawing the Overall Cluster Model

A Kubernetes cluster typically has a control plane and one or more worker nodes. The control plane receives requests and orchestrates resource state. Worker nodes provide the environment for Pods to run. In some small clusters, the control plane and workloads may reside on the same machine; the logical model still distinguishes these two roles.

```mermaid
flowchart TB
    User[Operator / kubectl]
    subgraph CP[Control plane]
        API[kube-apiserver]
        API <--> ETCD[(etcd - cluster state)]
        CM[kube-controller-manager]
        SCH[kube-scheduler]
        API <--> CM
        API <--> SCH
    end
    subgraph W1[Worker node A]
        K1[kubelet]
        CR1[Container runtime]
        P1[Pod / container]
        NET1[CNI - Pod network]
        VOL1[CSI - volume if needed]
        K1 --> CR1 --> P1
        CR1 --> NET1
        K1 --> VOL1
    end
    subgraph W2[Worker node B]
        K2[kubelet]
        CR2[Container runtime]
        P2[Pod / container]
        NET2[CNI - Pod network]
        K2 --> CR2 --> P2
        K2 --> NET2
    end
    User --> API
    API <--> K1
    API <--> K2
```

When finalizing your diagram, add arrows showing the main communication directions and note components that may be deployed differently depending on the Kubernetes distribution. Not every cluster has the same number of control plane machines or the same types of networking and storage plugins.

### 3.1. Component Roles

| Component | Role in the orchestration flow | Key takeaway |
|---|---|---|
| `kubectl` | Sends declarative requests to the API server | User-side tool; does not directly create containers on nodes |
| `kube-apiserver` | Exposes the Kubernetes API; handles authentication, authorization, admission, and resource requests | Central communication hub of the control plane |
| `etcd` | Stores cluster state data | Components access state through the API server in the standard Kubernetes model |
| `kube-controller-manager` | Runs controllers that compare actual state with desired state and take corrective actions | Controllers continuously reconcile; not a one-time execution step |
| `kube-scheduler` | Selects a suitable node for unscheduled Pods | The scheduler decides where a Pod is placed; it does not directly start containers |
| `kubelet` | Node agent that watches Pods assigned to the node and instructs the runtime to realize desired state | Primary component on a node coordinating Pod lifecycle |
| Container runtime | Pulls images when needed, creates execution environments, and runs containers via CRI | Common examples are containerd or CRI-O |
| CNI plugin | Configures Pod networking according to cluster implementation | Networking integration component, not a scheduler |
| CSI driver | Provisions and attaches volumes when workloads require storage | Only involved when a Pod needs CSI-managed volumes |

A Deployment is not placed directly onto a node by the scheduler. The Deployment controller manages a ReplicaSet; the ReplicaSet controller ensures the number of Pods matches the declared replica count. The scheduler then selects a node for each unassigned Pod. Only then does the kubelet on the chosen node coordinate with the runtime to initialize the Pod.

### 3.2. Desired State Control Loop

Kubernetes operates on a declarative model. Users describe the desired outcome, such as a Deployment maintaining three replicas. Controllers watch resources via the API server and continuously compare them against actual state. If only two Pods remain because one Pod was deleted, the controller creates a replacement Pod to move closer to the desired state.

This loop can be summarized as follows:

```mermaid
flowchart LR
    D[Desired state] --> C[Controller watches API]
    A[Actual state] --> C
    C -->|Detects drift| R[Takes corrective action]
    R --> A
    A -->|Updates status| C
```

A controller does not need to be manually invoked each time drift occurs. It continues watching and reconciling as changes happen. Therefore, deleting a Pod managed by a Deployment usually causes another Pod to be created to maintain the replica count.

## 4. Part B — Tracing the Flow from Declaration to Running Pod

Using a Deployment as an example, the YAML file describes three replicas of a web server. When running `kubectl apply`, the client sends a request to the API server. The API server authenticates the caller, checks permissions, runs admission processing, and validates the object before persisting the desired state in etcd.

```mermaid
sequenceDiagram
    actor User as Operator
    participant K as kubectl
    participant API as kube-apiserver
    participant DB as etcd
    participant DC as Deployment controller
    participant RC as ReplicaSet controller
    participant S as kube-scheduler
    participant KL as kubelet on node
    participant CR as Container runtime
    participant CNI as CNI plugin
    participant CSI as CSI driver if needed
    User->>K: kubectl apply -f web-demo.yaml
    K->>API: Send Deployment create/update request
    API->>API: Authentication, authorization, admission, validation
    API->>DB: Store Deployment object
    DB-->>API: Confirm persistence
    API-->>K: Return request result
    DC->>API: Watch Deployment
    DC->>API: Create or update ReplicaSet
    RC->>API: Create Pods per replica count
    S->>API: Watch unscheduled Pods
    S->>API: Record selected node (bind Pod)
    KL->>API: Watch Pods assigned to node
    KL->>CSI: Prepare volume if required by Pod
    KL->>CR: Request Pod/container creation via CRI
    CR->>CNI: Configure network for Pod sandbox
    CNI-->>CR: Complete network setup
    CR->>CR: Prepare image and start container
    KL->>API: Update Pod and container status
```

These steps occur asynchronously. `kubectl apply` can return immediately after the API server accepts and stores the object, while Pods are still waiting for the scheduler or being initialized. Therefore, the message `deployment.apps/... configured` does not mean the application is ready to serve traffic.

When needed, kubelet prepares volumes through volume plugins or a CSI driver. While creating the Pod sandbox, the container runtime invokes the CNI plugin to configure networking for the Pod. After the container starts, kubelet continues monitoring probes and updating status. A Pod is only considered ready to receive traffic once the appropriate readiness conditions are met.

## 5. Part C — Deploying a Workload and Observing Nodes

Create a file named `web-demo.yaml` with the following contents. The example includes a Namespace, Deployment, and Service. The Deployment requests three replicas; the Service selects Pods based on the label `app: web-demo`.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orchestration-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: orchestration-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: orchestration-lab
spec:
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

Apply the manifest:

```bash
kubectl apply -f web-demo.yaml
```

This command sends the objects in the file to the API server. Observe the resources created by the controllers:

```bash
kubectl get deployment,replicaset,pods -n orchestration-lab
kubectl get pods -n orchestration-lab -o wide
```

In the `-o wide` output, look for the `NODE` column. This is the node that the scheduler assigned to the Pod. Record the Pod name, node, status, and ready container count. You can monitor the transition process using:

```bash
kubectl get pods -n orchestration-lab -o wide --watch
```

Open another terminal to inspect details of a single Pod:

```bash
kubectl describe pod <pod-name> -n orchestration-lab
```

Replace `<pod-name>` with the actual name obtained from `kubectl get pods`. Under Events, look for events such as `Scheduled`, `Pulling`, `Pulled`, `Created`, `Started`, or error messages. Event names and order may vary depending on the runtime and cluster version.

### 5.1. Observing How the Service Finds Target Pods

A Service provides a stable access address for a group of Pods matching its selector. EndpointSlice reflects the endpoints that the Service can use. Check:

```bash
kubectl get service -n orchestration-lab
kubectl get endpointslices -n orchestration-lab -l kubernetes.io/service-name=web-demo
```

If a Pod is already running but not yet Ready, its corresponding endpoint may not yet be included in the ready endpoints list. This helps distinguish between a running container and an application that meets the criteria to receive traffic.

You can test accessing the Service from a machine with `kubectl` using port-forward:

```bash
kubectl port-forward service/web-demo 8080:80 -n orchestration-lab
```

Keep the command above running, then open `http://127.0.0.1:8080` in a browser or run `curl http://127.0.0.1:8080` in another terminal. Port-forward is for testing purposes; it does not replace Ingress configuration or mechanisms for exposing services to real users.

## 6. Part D — Observing the Self-Healing Mechanism

The Deployment maintains the replica count through a ReplicaSet. Pick a Pod in the test namespace and delete it:

```bash
kubectl get pods -n orchestration-lab
kubectl delete pod <pod-name> -n orchestration-lab
kubectl get pods -n orchestration-lab -o wide --watch
```

Observe the Pod count and the new Pod name. The deleted Pod is not restarted in place; the ReplicaSet detects that the Pod count is below the desired number and requests creating a replacement Pod. The scheduler may assign the new Pod to the same node or a different node depending on resources and scheduling policies.

Change the replica count to see the controller adjust the number of Pods:

```bash
kubectl scale deployment/web-demo --replicas=4 -n orchestration-lab
kubectl get pods -n orchestration-lab -o wide
```

Explain why the Pod count changes without you having to create individual Pods manually. Then scale the replicas back down to three to keep the environment tidy:

```bash
kubectl scale deployment/web-demo --replicas=3 -n orchestration-lab
```

## 7. Part E — Reading Status and Finding Bottlenecks

When a workload fails to reach the desired state, determine which stage it is stuck at. Use the following commands:

```bash
kubectl get pods -n orchestration-lab -o wide
kubectl describe deployment web-demo -n orchestration-lab
kubectl get events -n orchestration-lab --sort-by=.metadata.creationTimestamp
kubectl describe pod <pod-name> -n orchestration-lab
kubectl logs <pod-name> -n orchestration-lab
```

| Symptom | Stage to check | Troubleshooting direction |
|---|---|---|
| `Pending` with no node assigned | Scheduling | Check requests, node resources, taint/toleration, nodeSelector, or affinity; inspect Events |
| `Pending` even though a node is assigned | Pod preparation | Check volumes, PVCs, volume attach permissions, and auxiliary resources |
| `ErrImagePull` or `ImagePullBackOff` | Image pulling | Check image name/tag, registry, imagePullSecret, and network connectivity |
| Prolonged `ContainerCreating` | Pod initialization | Check Events, CNI, CSI, volumes, and runtime on the node |
| `CrashLoopBackOff` | Process inside container | Inspect logs, startup command, configuration, file permissions, and probes |
| `Running` but `0/1 Ready` | Readiness check | Check endpoint, port, path, startup duration, and application dependencies |
| Service has no ready endpoints | Selecting Pods for Service | Compare Service selector against Pod labels and Ready status |

`Running` only indicates that the Pod is bound to a node and has a container running according to reported status. It does not by itself prove that the application functions properly for business logic or that the Service can route traffic successfully.

## 8. Deliverables

Complete this hands-on exercise with a brief report containing:

1. **Cluster diagram:** showing the control plane, etcd, at least two worker nodes in the model, kubelet, runtime, and Pod placement. If the actual environment only has one worker node, clearly note that this is an illustrative model.
2. **Flow diagram:** illustrating `kubectl` → API server → etcd → controller → ReplicaSet/Pod → scheduler → kubelet → runtime. Mark CNI and CSI at the Pod preparation step where needed.
3. **Deployment evidence:** outputs of `kubectl get nodes -o wide`, `kubectl get deployment,replicaset,pods -o wide -n orchestration-lab`, and Events of at least one Pod.
4. **Self-healing evidence:** record the replica count before and after deleting a Pod, along with an explanation of how the controller created a replacement Pod.
5. **Observations:** point out the differences between an object accepted by the API server, a Pod assigned to a node by the scheduler, a running container, and a Ready Pod.

Do not include tokens, kubeconfigs, certificates, or authentication credentials in your submission. You may redact internal addresses and sensitive resource names according to your learning environment's rules.

## 9. Self-Check Questions

1. Why can `kubectl apply` return successfully while a Pod remains in `Pending` state?
2. How do the responsibilities of the Deployment controller and ReplicaSet controller differ?
3. Which component decides which node a Pod will run on? Which component instructs the runtime to create the container?
4. If a Pod managed by a Deployment is deleted, why is the replica count usually restored?
5. What information should be checked when a Pod is `Running` but not yet `Ready`?
6. How does a Service use selectors and EndpointSlices to route traffic to appropriate Pods?

When answering, point directly to the corresponding components in your diagrams and relate them to the evidence obtained from `kubectl`, rather than just memorizing component names.

## 10. Cleaning Up the Lab Environment

After saving your diagrams and evidence, delete the exercise resources:

```bash
kubectl delete namespace orchestration-lab
```

This command deletes the Deployment, Pods, Service, and namespaced resources inside `orchestration-lab`. Only run it on the namespace created by this hands-on exercise.
