# From a Single Container to Multi-Replica Applications Across Multiple Machines

An application running successfully inside a single container only answers one question: **“How do we package and launch the application?”** Once real users arrive, the problem quickly expands: what if the host goes down, how do we serve many concurrent requests, how do we roll out updates without disrupting service, and how do we locate the right container when its address keeps changing?

This is why Kubernetes enters the application delivery pipeline. Kubernetes is a **container orchestration** platform: we describe the desired state of workloads, and the system coordinates multiple machines to create, maintain, distribute, and replace the required instances. This lesson belongs to the **Kubernetes Overview** chapter and lays the groundwork for studying Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, monitoring, and troubleshooting.

After this lesson, you will be able to:

- Explain why running a single container on one machine does not meet high-availability and scaling requirements.
- Distinguish containers, Pods, Nodes, Deployments, ReplicaSets, and Services by their practical roles.
- Trace the path of a request across multiple replicas and how Kubernetes recovers failed Pods.
- Deploy a multi-replica web workload, inspect Pod placement, scale replicas, and perform a rolling update.
- Identify the conditions required for multiple replicas to genuinely improve reliability, as well as the limits of self-healing.

## 1. Starting Point: A Single Container on One Machine

Suppose a team builds an e-commerce website. The application is packaged as an image, and the team tests running an HTTP server with Docker:

~~~bash
docker run -d --name web-demo -p 8080:80 nginx:1.27-alpine
docker ps
~~~

A browser visits `http://localhost:8080` and receives the default NGINX page. This model is straightforward:

~~~text
User
    |
    v
Host A :8080
    |
    v
NGINX Container :80
~~~

The container packages the application and its required dependencies; Docker or the container runtime runs the process. However, with **one container on one machine**, we face several limitations:

| Situation | Consequence with a single container |
| --- | --- |
| The process inside the container crashes | No instance remains to serve traffic until a restart mechanism kicks in. |
| Host A fails or loses connectivity | Restarting the container on Host A itself cannot resolve the outage. |
| Traffic spikes sharply | A single process or machine can exhaust CPU, RAM, connections, or bandwidth. |
| A new version needs to be deployed | Stopping the old container to replace it with a new one can cause downtime. |
| Wanting to run multiple containers | You must manually place containers across machines, track addresses, and balance traffic. |
| Instance addresses change | Clients or proxies pointing to the old address may lose connectivity. |

You could run `docker run` multiple times on different ports, set up a reverse proxy, and write scripts to monitor processes. But once there are tens or hundreds of instances across multiple machines, manually maintaining instance lists, health states, and update workflows becomes unwieldy. **Orchestration** solves that coordination problem through a unified model.

### Vertical scaling vs. horizontal scaling

- **Vertical scaling (scale up):** adding CPU or RAM to a single machine/instance. This hits hardware limits and leaves you dependent on that single machine.
- **Horizontal scaling (scale out):** running multiple replicas of an application and distributing requests among them. If one replica fails, remaining replicas can continue serving.

Horizontal scaling works best when replicas **can handle requests independently**, such as stateless APIs or web servers serving static content. Simply duplicating database containers does not automatically create data consistency or failover capability; stateful workloads require dedicated design.

## 2. From One Machine to a Kubernetes Cluster

A **Kubernetes cluster** consists of machines—physical or virtual—working together to run workloads. Each machine is a **Node**. The shared coordination layer is the **control plane**; execution nodes running applications are typically called **worker nodes**. Depending on the environment, a single node may serve multiple roles.

| Component | Primary responsibility |
| --- | --- |
| `kube-apiserver` | Gateway accepting requests and configuration declarations; `kubectl` communicates with the cluster through this API. |
| `etcd` | Key-value data store persisting configuration and cluster state. |
| `kube-scheduler` | Selects a suitable node for Pods that have not yet been assigned a placement. |
| `kube-controller-manager` | Runs controllers that continuously compare actual state with desired state. |
| `kubelet` on a node | Watches Pods assigned to the node and coordinates with the container runtime to run containers. |
| Container runtime | Pulls images, creates, and manages container lifecycles as requested by kubelet. |
| CNI / network dataplane | Provides Pod network connectivity; Service routing may use kube-proxy or another mechanism such as eBPF. |

### Core idea: desired state

With manual execution, you command “create this container now.” In Kubernetes, you declare **“I want three replicas of this application at all times.”** Controllers continuously work to drive the actual state toward the desired state; this process is called **reconciliation**.

For example:

1. An operator declares a Deployment desiring **3 replicas**.
2. The Deployment manages a ReplicaSet; the ReplicaSet creates Pods to reach the desired count.
3. The Scheduler chooses nodes for pending Pods; kubelet and the container runtime on each node launch the containers.
4. A Pod is deleted or terminates unexpectedly. The ReplicaSet detects the missing replica and creates a replacement Pod.
5. The new Pod is scheduled onto an eligible node; it may land on a different node and receive a different IP address.

Kubernetes operates via continuous check-and-adjust cycles, **not an instant atomic operation that guarantees the system is always healthy**. Creating a new Pod still depends on resources, images, placement policies, networking, and cluster state.

## 3. How Do the Objects Connect Together?

Moving from a single container to a distributed workload requires clearly distinguishing the layers:

- **Container:** an application process along with its runtime environment packaged in an image.
- **Pod:** the smallest deployable and schedulable unit in Kubernetes. A Pod usually holds one primary application container, though it may hold multiple tightly coupled containers. Containers in the same Pod share the Pod's network namespace and can share volumes.
- **Node:** a machine that the scheduler can select to run Pods. One node typically runs many Pods.
- **ReplicaSet:** a controller ensuring the number of Pods matching a label selector and Pod template.
- **Deployment:** a higher-level object managing stateless workloads, including replica count, Pod template, updates, and rollbacks. A Deployment creates/manages ReplicaSets on the operator's behalf.
- **Service:** a stable address and name allowing clients to reach a matching group of Pods, even as individual Pods are replaced.

The diagram below illustrates a state **achievable** on a multi-node cluster:

~~~mermaid
flowchart TB
    D["Deployment: web-demo<br/>replicas = 3"] --> R["ReplicaSet"]
    R -. "maintains Pod count" .-> A["Pod web-1<br/>Node A"]
    R -. "maintains Pod count" .-> B["Pod web-2<br/>Node B"]
    R -. "maintains Pod count" .-> C["Pod web-3<br/>Node C"]
    U["In-cluster client"] --> S["Service: web-demo"]
    S --> A
    S --> B
    S --> C
~~~

In this diagram, **Deployment/ReplicaSet** handles Pod count and lifecycle; **Service** handles the access path to Pods ready to accept requests. These are two independent responsibilities. Services do not create Pods, and Deployments do not by themselves give clients a stable network endpoint.

Three replicas **do not guarantee** placement across three separate machines. The scheduler can place multiple Pods on the same node, especially in single-node clusters or when other nodes lack capacity. Controlling distribution requires appropriate scheduling policies, which we will try in the hands-on section.

### Why not manage individual Pods directly?

Pods are designed as **replaceable** units. When scaling from 3 to 5 replicas, you should not manually create two more Pods and track each Pod name. You update the replica count on the Deployment; controllers handle the rest. A replacement Pod typically has a new name and IP, while retaining the labels so the Service can find it.

A Pod is not “an immortal container.” Containers can be restarted by kubelet **inside the same Pod** according to the restart policy; if a Pod is deleted or its node is lost, the controller creates **another Pod**. Distinguishing these two mechanisms helps interpret events and troubleshoot accurately.

## 4. Request Path: Services and Networking

Suppose three web Pods all carry the label `app: web-demo`. Each Pod has its own IP on the cluster network, but that IP is not meant to be hardcoded by clients. A Service with selector `app: web-demo` identifies the target Pods.

Basic flow when the client resides in the same cluster:

~~~text
Client ---> DNS: web-demo.demo-k8s.svc.cluster.local
       ---> Service ClusterIP:80
       ---> one of the ready Pod endpoints:80
~~~

Key points to understand:

1. **Labels and selectors** link a Service to its group of Pods. Mismatched labels can leave a Service with no endpoints.
2. **EndpointSlice** stores and publishes the endpoints selected by a Service, including readiness conditions. The data plane uses this data to route connections.
3. **Readiness probes** indicate whether a Pod is ready to accept traffic. Unready Pods are normally excluded as targets for standard Service traffic.
4. A Service provides a **stable DNS name and virtual IP within the cluster**, but does not guarantee every HTTP request is distributed in a strict round-robin fashion. Balancing behavior depends on connections, protocols, and the network implementation.
5. `ClusterIP` serves within the cluster network scope by default. For external user access, you can use `LoadBalancer`, `NodePort`, or Ingress/Gateway with an appropriate controller and network infrastructure.

A Service does not replace an application load balancer in all scenarios. For example, a long-lived TCP connection may continue pinning to the same backend. Applications must design session management, timeouts, and connection draining during rollouts.

## 5. Hands-On: Running Three Replicas on a Cluster

This lab uses an NGINX image to make orchestration mechanisms clear before introducing business application logic. Commands assume you have `kubectl` and permission to create Deployments and Services in a test cluster.

### 5.1. Check the environment

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace demo-k8s
~~~

Verify the context before acting to avoid deploying to the wrong cluster. A **single-node** cluster is still sufficient to learn Deployments and Services; to observe replicas spread across multiple machines, the cluster needs at least **two schedulable nodes** with working Pod networking and adequate resources. The `demo-k8s` namespace limits the scope of this lab.

### 5.2. Declare the Deployment and Service

Create a `web-demo.yaml` file on the machine running `kubectl` with the following contents:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: web-demo
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

Explanation of key declarations:

| Declaration | Effect |
| --- | --- |
| `replicas: 3` | Requests the Deployment to maintain three Pod replicas. |
| `selector.matchLabels` and `template.metadata.labels` | Identifies Pods belonging to the Deployment; both label sets must match. |
| `image` | NGINX image used inside each Pod. For production, use tightly controlled versions and consider pinning digests. |
| `requests` | CPU/RAM amount the scheduler uses to evaluate whether a node can fit the Pod; not a forced actual usage floor. |
| `limits` | Runtime resource caps enforced; exceeding the memory limit can lead to an OOM kill, while CPU limits can cause throttling. |
| `readinessProbe` | When failing, the Pod is not ready to receive traffic through the Service. |
| `livenessProbe` | When failing repeatedly beyond the default threshold, kubelet may restart the container to recover. |
| `topologySpreadConstraints` | Prefers spreading Pods evenly across node hostnames (`kubernetes.io/hostname`). |
| Service `selector` | Selects Pods with `app: web-demo`. |
| Service `port` / `targetPort` | Clients call the Service on port 80; traffic is forwarded to port 80 on target Pods. |

In this example, `whenUnsatisfiable: ScheduleAnyway` means **prefer** spreading evenly while still allowing Pods to be scheduled on other nodes even if the spread constraint is violated, avoiding blocking scheduling. Therefore, even with three replicas, you must **inspect actual state** before assuming the workload is spread across multiple machines. In systems requiring strict distribution, consider `DoNotSchedule`, topology constraints, anti-affinity, and node capacity; if constraints cannot be met, Pods may stay `Pending`.

The HTTP probes here fit NGINX serving a page at `/`. For real applications, create readiness and liveness endpoints with clear semantics, avoiding liveness checks that depend directly on external systems and trigger mass restarts when another service has an outage.

### 5.3. Apply desired state

~~~bash
kubectl -n demo-k8s apply -f web-demo.yaml
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get deployment,replicaset,pods,service -o wide
kubectl -n demo-k8s get pods -l app=web-demo -o wide
~~~

Observe the output:

- The Deployment shows `DESIRED` (or desired replicas) equal to 3; the `READY` column shows how many Pods are ready.
- Each Pod row has a `NODE` column: this is your proof of which machine each replica is running on.
- `READY 1/1` on a Pod typically means the single container inside the Pod is ready; `Running` alone does not guarantee readiness.
- The Service has a `CLUSTER-IP` and a stable name; Pods have dynamically generated names like `web-demo-...` and their own IPs.

If three ready Pods have not come up, inspect status before moving on:

~~~bash
kubectl -n demo-k8s describe deployment web-demo
kubectl -n demo-k8s get events --sort-by=.lastTimestamp
~~~

### 5.4. Access the service

Since the Service in this example is `ClusterIP`, a simple way to test from the machine with `kubectl` is port forwarding:

~~~bash
kubectl -n demo-k8s port-forward service/web-demo 8080:80
~~~

In another terminal window:

~~~bash
curl http://localhost:8080/
~~~

You will see the HTML response from NGINX. `port-forward` is a tunnel for testing and administration; it is **not** a stable way to expose applications to Internet users. Exposing traffic outside the cluster in real deployments requires configuring an Ingress/Gateway solution or an appropriate Service type.

You can check the backends selected by the Service with:

~~~bash
kubectl -n demo-k8s get endpointslices \
  -l kubernetes.io/service-name=web-demo
kubectl -n demo-k8s describe service web-demo
~~~

Note: a trailing `\` in shell examples indicates line continuation on Unix shells. In PowerShell, run the `get endpointslices` command on **a single line** and omit the line-continuation character.

## 6. Failure Experiment: What Do Replicas Actually Mean?

### 6.1. Delete a test Pod

Copy one Pod name from `kubectl get pods` output and replace `POD_NAME` below:

~~~bash
kubectl -n demo-k8s get pods -l app=web-demo -o wide
kubectl -n demo-k8s delete pod POD_NAME
kubectl -n demo-k8s get pods -l app=web-demo -w
~~~

Press `Ctrl+C` to stop watching `-w`. As one Pod is deleted, the ReplicaSet creates a new Pod to restore three replicas. This demonstrates **self-healing based on desired state**. If the remaining Pods can handle the load, the service can continue serving during the replacement.

However, deleting a Pod is **not equivalent** to losing an entire node. When a node loses contact, Kubernetes takes time to detect the unhealthy node, mark its status, handle unavailable Pods, and create replacements if appropriate. Recovery duration depends on controller configuration, node conditions, and dependencies such as volumes.

### 6.2. Three Pods on one node do not tolerate multi-node failures

Compare two ways of placing three replicas:

| Placement | If Node A fails |
| --- | --- |
| All three Pods on Node A | All replicas lose availability together; must wait for replacement on other nodes if eligible nodes remain in the cluster. |
| One Pod on Node A, two Pods on Nodes B/C | Pods on Nodes B/C can keep serving, provided the Service, network, and other dependencies remain healthy. |

This is the difference between **multiple replicas** and **failure domain diversity**. Servers, racks, availability zones, and geographic regions are distinct failure domains. Placing Pods on multiple nodes within a single zone does not protect against losing that entire zone.

Kubernetes can assist with placement using `topologySpreadConstraints`, pod anti-affinity, and scheduling constraints. However, if node capacity is insufficient or constraints are too strict, some Pods will stay `Pending`. Always balance desired spread against actual scheduling feasibility.

## 7. Scaling Replicas and Updating Versions

### 7.1. Manual scaling

When scaling from three to five replicas:

~~~bash
kubectl -n demo-k8s scale deployment/web-demo --replicas=5
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get pods -l app=web-demo -o wide
~~~

The Deployment updates the desired state to five replicas, the ReplicaSet creates additional Pods, and the scheduler finds suitable nodes. Increasing replicas **does not infinitely increase throughput**: new Pods require resources, images may need to be pulled, and databases or backing services can remain bottlenecks.

Running `kubectl scale` modifies state directly in the cluster. If you later reapply `web-demo.yaml` which declares `replicas: 3`, the replica count may revert to 3. In GitOps or declarative workflows, update the **managed configuration source** to avoid unintended state overwrites.

### 7.2. Rolling update

Deployments support gradual version transitions. For example, switching NGINX to a newer image:

~~~bash
kubectl -n demo-k8s set image deployment/web-demo web=nginx:1.28-alpine
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s rollout history deployment/web-demo
kubectl -n demo-k8s get pods -l app=web-demo -o wide
~~~

With the `RollingUpdate` strategy in the manifest:

- `maxSurge: 1` permits having at most one extra Pod above the desired replica count during updates.
- `maxUnavailable: 1` permits at most one desired replica to be temporarily unavailable during rollout.
- The Deployment creates a ReplicaSet for the new Pod template, gradually scales up new Pods and scales down old Pods; readiness probes determine when new Pods are ready.

If the new image fails or probes do not pass, inspect events, rollout status, and logs before deciding to roll back:

~~~bash
kubectl -n demo-k8s describe deployment web-demo
kubectl -n demo-k8s rollout undo deployment/web-demo
kubectl -n demo-k8s rollout status deployment/web-demo
~~~

Rolling back restores the Pod template to a previous revision if history is retained; it **does not revert** written data or application migrations. For real systems, you need data compatibility strategies, graceful shutdown, health checks, and performance testing—not just a rollout success message.

### 7.3. Autoscaling instead of manual scaling

**Horizontal Pod Autoscaler (HPA)** can adjust replica counts based on configured metrics, such as CPU usage relative to CPU requests. Illustrative example:

~~~bash
kubectl -n demo-k8s autoscale deployment web-demo \
  --cpu-percent=70 --min=3 --max=10
kubectl -n demo-k8s get hpa
~~~

HPA depends on an active metrics source, typically Metrics Server for CPU/memory metrics; advanced metrics require additional adapters or solutions. The NGINX demo may not generate enough load for HPA to scale up replicas. When HPA manages replica count, continuously applying a fixed `replicas` field from a declarative pipeline can cause desired-state contention. Clarify which component owns scaling.

## 8. When Is Self-Healing Still Not Enough?

Kubernetes helps recover the **infrastructure running the application**, but end-to-end availability also depends on service design.

**Data and state.** If each Pod writes files to the container's ephemeral filesystem layer, data can vanish when the container or Pod is replaced. Volumes can provide lifecycle-appropriate storage, but a PersistentVolume does not automatically turn into a synchronized data store across replicas. Stateful applications like databases and message brokers need replication, consistency, backup/restore strategies, and typically use StatefulSets with appropriate storage.

**User sessions.** If login state lives only in one Pod's memory, the next request may hit another Pod and lose the session. Consider a shared session store, stateless tokens, or state synchronization mechanisms instead of assuming a Service always pins a user to the same Pod.

**Shared dependencies.** Three API replicas calling a single database do not make that database highly available. Inspect every shared point of failure: DNS, networking, certificates, storage, databases, gateways, and the cluster control plane itself.

**Safe deployments.** Readiness probes prevent sending traffic to unready Pods; liveness probes should only check conditions recoverable by restarting. For slow startups, consider startup probes. Configuring `terminationGracePeriodSeconds`, shutdown signals, connection draining, and PodDisruptionBudgets can reduce maintenance disruptions, though not eliminate all outages.

**Resources and security.** Requests/limits should be grounded in measurements; setting them too low can cause throttling or OOMs, while setting them too high prevents scheduling. Use ServiceAccounts and least-privilege RBAC; place configuration in ConfigMaps, sensitive data in Secrets, and enforce proper secret management. Never rely on replica counts as a substitute for monitoring, logging, and alerting.

## 9. Layer-by-Layer Troubleshooting

When a workload does not reach desired state, inspect along the path **Deployment → ReplicaSet → Pod → Node → Service → EndpointSlice → application**. This identifies the responsible component before changing configuration.

| Symptom | Diagnostic question | Starting command |
| --- | --- | --- |
| Deployment `READY` lower than desired | Have Pods been created, and what events does the controller report? | `kubectl -n demo-k8s describe deployment web-demo` |
| Pod `Pending` | Do nodes have enough requests, or are there taints or topology constraints? | `kubectl -n demo-k8s describe pod POD_NAME` |
| `ImagePullBackOff` | Does the image/tag exist and does the node have permission to pull it? | `kubectl -n demo-k8s describe pod POD_NAME` |
| `CrashLoopBackOff` | Is the startup process failing or is the liveness probe restarting the container? | `kubectl -n demo-k8s logs POD_NAME --previous` |
| Pod `Running` but `0/1 Ready` | Are the readiness probe path, port, and startup delay correct? | `kubectl -n demo-k8s describe pod POD_NAME` |
| Cannot reach Service | Do selector and Pod labels match? Are there ready endpoints? | `kubectl -n demo-k8s describe service web-demo` |
| HPA not increasing replicas | Are metrics, requests, and scaling conditions properly satisfied? | `kubectl -n demo-k8s describe hpa` |

Additional commands:

~~~bash
kubectl -n demo-k8s get pods -o wide
kubectl -n demo-k8s get events --sort-by=.lastTimestamp
kubectl -n demo-k8s logs deployment/web-demo --all-containers=true --tail=50
kubectl -n demo-k8s get endpointslices -l kubernetes.io/service-name=web-demo
kubectl get nodes -o wide
~~~

Commands like `logs deployment/...` may select a single representative Pod. When investigating uneven failures across replicas, fetch individual Pod names and inspect logs separately, along with labels, image versions, and the nodes where Pods run. `kubectl describe` commonly reveals scheduling/probe events; `kubectl logs --previous` is especially helpful when a container has just restarted.

## 10. Mapping Single Docker Containers to Kubernetes

| Running a single container | Deploying with Kubernetes |
| --- | --- |
| `docker run IMAGE` | Declare the container inside a Deployment's Pod template, then `kubectl apply`. |
| Restart process manually with scripts or restart policies | Kubelet handles container restarts; Deployment/ReplicaSet maintains Pod count. |
| Manually launch more containers for load | Increase `replicas` or use HPA when a metrics source is available. |
| Hardcode a container's IP/port | Use a Service with selectors and stable cluster DNS. |
| Pick a machine manually | Scheduler picks a node based on declared resources and constraints. |
| Swap images via stop/start | Deployment performs rollouts and keeps revision history for rollbacks. |
| Read logs directly on the host | Use `kubectl logs` and centralized log aggregation at scale. |
| Mount host directories/volumes directly | Use volumes, PVC/PV, and storage classes suited to the data lifecycle. |

The key shift is moving from **managing individual containers** to **describing how a service should exist**. Kubernetes coordinates resources and lifecycles; the development team remains responsible for application correctness, data architecture, and operational workflows.

## 11. Practice Exercises

1. **Read status:** deploy the manifest in section 5, record the ready Pod count, each Pod's node name, and the ClusterIP address. Explain why `replicas: 3` is insufficient to conclude three separate machines are serving traffic.
2. **Observe self-healing:** delete a Pod and watch the replacement Pod. Compare names, IPs, and nodes before and after. Identify which component maintains the replica count.
3. **Test Service behavior:** change the Service `selector` to a label matching no Pods, observe EndpointSlice and test connectivity, then restore the selector. Explain why Pods remain `Running` even though the Service cannot reach the application.
4. **Practice rollouts:** update the image, inspect `rollout history`, and roll back. Describe the role of the readiness probe in admitting new Pods to serve traffic.
5. **Design scenario:** suppose an API has four replicas across two nodes but shares a single database. List failure scenarios that multiple API replicas handle and scenarios that still cause a total application outage.

Once finished with the lab and you no longer need the resources, you can clean up the test namespace:

~~~bash
kubectl delete namespace demo-k8s
~~~

Run that command only after confirming the `demo-k8s` namespace is your test environment, since it deletes **all resources within that namespace**.

## Key Takeaways

A single container solves the problem of **packaging and running an application**. Kubernetes adds a **desired-state** model to operate multiple replicas across multiple nodes. **Pods** are the deployment unit, **Deployment/ReplicaSet** maintains and updates replicas, the **scheduler** chooses placement, and **Services** provide a stable access point to matching Pods. To achieve genuine fault tolerance, you must address replica placement, readiness, resources, networking, storage, and shared dependencies. Pod count is the starting point of availability, not an automatic guarantee of availability.
