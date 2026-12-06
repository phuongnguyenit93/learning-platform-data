# Preparing Linux, Container, Networking, and YAML Knowledge Needed for Kubernetes Practice

## Objectives and Scope

Before setting up a Kubernetes cluster or deploying workloads, learners need to recognize the system layers that Kubernetes relies on: **Linux** provides processes, filesystems, resources, and isolation mechanisms; **containers** package applications to run; **networking** connects nodes, Pods, Services, and users; and **YAML** represents resources along with their desired state for Kubernetes to orchestrate.

This is the foundation for continuing to learn Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, and then practicing deploying, updating, monitoring, and troubleshooting on a cluster safely.

After this lesson, you will be able to:

1. Read information about a Linux machine and inspect processes/services, CPU, RAM, disk, and basic logs.
2. Distinguish between image, container, container runtime, Pod, and the role of isolation features in the Linux kernel.
3. Explain IP, port, DNS, CIDR, routing, and the connection path between a Pod and a Service.
4. Read and write a valid YAML manifest on your own, distinguishing *apiVersion*, *kind*, *metadata*, *spec*, and *status*.
5. Perform a pre-cluster-creation check and use Kubernetes tools to observe errors by layer.

**Practice prerequisites:** use a Linux machine/VM or lab environment with appropriate permissions; the final part also requires a test Kubernetes cluster and *kubectl*. Administrative privileges on a production environment are not required to complete this foundational knowledge section.

## 1. Map from Operating System to Kubernetes Workload

~~~mermaid
flowchart TB
    U["User / CI-CD<br/>kubectl, YAML manifests"]
    A["Kubernetes API<br/>records desired state"]
    C["Control plane<br/>controllers and scheduler"]
    N["Worker node"]
    K["kubelet"]
    R["Container runtime<br/>via CRI"]
    P["Pod: one or more containers"]
    L["Linux kernel<br/>processes, namespaces, cgroups, networking"]
    NET["CNI / DNS / Service dataplane<br/>connects workloads"]
    U --> A
    A <--> C
    C --> N
    N --> K
    K --> R
    R --> P
    P --> L
    P <--> NET
~~~

These concepts must be kept distinct:

- **Node:** a physical or virtual machine that is a cluster member; typically runs kubelet and a container runtime.
- **Container:** an application process running in an environment with isolation mechanisms and resource limits; containers usually share the host's Linux kernel.
- **Pod:** the smallest deployable unit managed by Kubernetes; containers in the same Pod share a network namespace and can communicate over *localhost*.
- **Deployment:** declares how to maintain and update a set of Pods via a ReplicaSet.
- **Service:** provides a stable address/access point to Pods matching a selector; actual serving capability also depends on endpoints and readiness.
- **Kubernetes Namespace:** a logical scope for many API objects. Different from a **Linux namespace**, which is a Linux kernel mechanism that isolates process resources.

Kubernetes uses a **desired state** model: manifests describe the target, while the scheduler, controllers, and kubelet coordinate to bring the observed state closer to the target. Therefore, when a Pod is not Ready, look for the cause at the corresponding layer instead of simply re-running *apply*.

## 2. Linux: Essential Operations Before Working with Nodes

### 2.1. Shell, Permissions, and the Filesystem

Basic operations you should be able to perform:

| Topic | Example Commands | Purpose |
|---|---|---|
| Identify environment | *pwd*, *whoami*, *id*, *uname -r* | Know the current directory, identity, groups, and kernel version. |
| View OS information | *cat /etc/os-release* | Distinguish the Linux distribution and package management mechanism. |
| Browse files and permissions | *ls -la*, *stat filename*, *cat filename* | Understand owner/group and *rwx* bits. |
| Search and filter content | *find*, *grep*, *less*, *tail* | Trace configurations and logs. |
| Resource statistics | *free -h*, *df -h*, *lsblk* | Check RAM, disk space, and block devices. |
| Inspect processes | *ps aux*, *top* | Analyze processes consuming CPU/RAM. |
| Inspect services | *systemctl status service-name* | Check services when the host uses systemd. |
| View logs | *journalctl -u service-name* | Read logs of a systemd service. |

Example of inspecting a Linux node:

~~~bash
whoami
id
uname -r
cat /etc/os-release
free -h
df -h
lsblk
ip -br address
ip route
~~~

Answer for yourself: what OS is the machine running, how much RAM is available, how much free space remains on the data partition, which IP address belongs to the primary network interface, and where does the default route go?

**Linux permissions:** regular users can usually read basic information, but modifying services, networking, firewalls, or system directories requires administrative privileges. *sudo* elevates privileges for a single command, so use it only when truly necessary and after understanding its impact. A *kubeconfig* file may contain certificates, keys, or tokens; never publicly post this file or logs that expose credentials.

### 2.2. Processes, systemd, and Logs

On a Kubernetes node installed using a traditional model, *kubelet* runs as a host service, while containers are managed by the runtime. Depending on the distribution and installation method, components or service names may differ.

~~~bash
# Only meaningful on a machine with kubelet installed and using systemd
systemctl status kubelet
systemctl status containerd

# View logs when granted access permissions
journalctl -u kubelet --since "15 minutes ago" --no-pager
~~~

When kubelet is not working, the questions to check are whether the service is running, whether there are errors connecting to the API server, whether the container runtime is ready, and whether the machine is out of resources. Do not restart services en masse before understanding the error logs.

### 2.3. Resources and the Linux Mechanisms Behind Containers

Two capabilities of the Linux kernel play an important role:

- **Namespaces** isolate a process's view of PIDs, networking, mounts, hostname, users, etc. Depending on configuration, a container may not see all host processes or network interfaces.
- **cgroups** track and limit resources of a group of processes, especially CPU and memory. In Kubernetes, *resources.requests* assists scheduling decisions; *resources.limits* affects how the runtime/kernel enforces limits when applied. Request and limit are two different concepts.

For example, a CPU request of *100m* means 0.1 CPU; a memory request of *128Mi* corresponds to 128 mebibytes. When memory hits its limit, a container may be terminated due to OOM; if a node lacks resources, the scheduler may not be able to place the Pod and the Pod stays in the Pending state.

Disk space is also important: image/container layers, logs, and temporary data consume node disk capacity. A PersistentVolume provides a way to attach storage for workloads, but that does not mean application data is stored in etcd.

### 2.4. Host Conditions to Check Before Building a Cluster

Before a lab with *kubeadm*, *kind*, or *minikube*, determine:

- CPU, RAM, disk capacity, and network connectivity suited to the lab's scale.
- Linux/kernel version, CPU architecture, and container/virtualization capabilities corresponding to the chosen tool.
- Reliable hostname, IP address, DNS resolution, and time synchronization.
- Supported runtime and driver; with *kubeadm*, verify a CRI-compatible container runtime and kubelet configuration.
- Firewall mechanisms and required ports according to the **exact** deployment tool, network plugin, and network policy.
- Swap and cgroups approach according to the Kubernetes/kubelet version in use. Do not mechanically apply the old rule "every cluster must always disable swap": swap usage depends on configuration and version.

Do not arbitrarily modify iptables, sysctl, swap, or disable the firewall on a shared machine just "to make the lab run." First read the requirements of the deployment tool and verify the cause.

## 3. Containers: From Image to Managed Process

### 3.1. Image, Registry, Container, and Runtime

| Concept | Meaning | Example |
|---|---|---|
| Image | Content-addressable immutable package containing the filesystem and metadata needed to run an application; usually distributed in layers. | Nginx image on a registry. |
| Registry | Service that stores/distributes images. | Private registry or public registry. |
| Container | A running or stopped instance created from an image, with its own writable state layer. | Nginx process serving HTTP. |
| Container runtime | Component that manages container lifecycle and coordinates with the kernel. | containerd, CRI-O, lower-level runtimes such as runc. |
| CRI | Interface Kubernetes uses for kubelet to communicate with the runtime. | Kubelet works with containerd via CRI. |

~~~mermaid
flowchart LR
    D["Application source + Dockerfile"]
    I["Build into image"]
    G["Registry"]
    K["Kubelet"]
    R["Runtime (CRI)"]
    P["Container in Pod"]
    D --> I --> G
    G -->|"pull"| R
    K -->|"request create / stop"| R
    R --> P
~~~

Modern Kubernetes communicates with runtimes via CRI; **do not assume every node must have Docker Engine** or assume *docker ps* will list all Pods when a node uses containerd. On a node you administer, *crictl* can help diagnose CRI if configured; on a managed cluster, start with the Kubernetes API.

### 3.2. Reading a Dockerfile at a Foundational Level

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
USER 10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
~~~

Meaning:

- *FROM* selects the base image; *WORKDIR* sets the working directory; *COPY* places files into the image.
- *USER* chooses the identity running the process. Production environments should avoid running as root when unnecessary.
- *CMD* declares the default command; the application must exist inside the image and actually be able to start.
- *EXPOSE* is metadata describing the port the application typically listens on; **it does not automatically publish the port to the host**.

This is an example for reading a Dockerfile, not a complete application: an *app.py* file actually listening on port 8080 is needed. In real workloads, you also need to pay attention to secret management, image provenance, vulnerability scanning, filesystem permissions, and explicit tags/digests.

### 3.3. Distinguishing Local Operations from Cluster Operations

On a practice machine with Docker Engine, the following commands help illustrate the container lifecycle independently of Kubernetes:

~~~bash
docker image ls
docker run --rm --name web-demo -d -p 127.0.0.1:8080:80 nginx:stable
docker ps
curl -I http://127.0.0.1:8080/
docker logs web-demo
docker stop web-demo
~~~

If Docker is not installed or you lack permission to use the daemon, skip this exercise. Port 8080 must be free; the mapping *-p 127.0.0.1:8080:80* publishes only to host loopback to reduce access scope.

With Kubernetes, the corresponding process happens through Pod/Deployment manifests, kubelet, and the runtime. When debugging an application, distinguish three states:

- **ImagePullBackOff:** kubelet has not been able to pull the image (name/tag, registry, authentication, or connectivity).
- **CrashLoopBackOff:** the container was attempted to start, but the process repeatedly fails; inspect logs and configuration rather than immediately concluding a network error.
- **Running but not Ready:** the container process may still be running, but the readiness probe or readiness conditions have not been met.

### 3.4. Differences Between a Pod and a Container

A Pod can contain a primary container and helper containers. Containers in the same Pod typically share an IP and network namespace, so if two containers listen on the same TCP port on the same IP, they can have a port conflict. They can use *localhost* to call each other, whereas two different Pods **cannot** use *localhost* to communicate with each other.

A Pod has its own lifecycle; when a Pod is replaced, the new Pod's IP address may be different. Applications needing stable communication with a group of Pods should use a Service instead of hard-coding Pod IPs.

## 4. Networking: Minimal Knowledge to Understand Pods and Services

### 4.1. IP, Subnet, CIDR, Gateway, and Routing

An IP address identifies an interface at the network layer. A CIDR prefix defines the network portion, for example:

| Example | How to Read |
|---|---|
| 192.168.56.10/24 | An address belonging to the 192.168.56.0/24 network. |
| 10.244.0.0/16 | A range commonly chosen as an example for a Pod network; not a universal Kubernetes default. |
| 10.96.0.0/12 | A common example range for Services; actual configuration may vary. |
| 127.0.0.1 | Loopback of the network namespace running the command; inside a container it is not the host by default. |

On Linux:

~~~bash
ip -br address     # IPs bound to interfaces
ip route           # routing table, including default route
ss -lnt            # listening TCP ports
getent hosts localhost
~~~

A **Gateway** is the forwarding point when the destination lies outside the directly connected subnet. **Routing** decides which interface or next hop a packet traverses. **NAT** can translate addresses/ports as traffic passes through an intermediary point; this is a common mechanism at network ingress/egress layers and in some Service implementations.

When planning a cluster build, the node network, Pod CIDR, Service CIDR, and corporate/VPN networks must be chosen to avoid conflicts or overlaps that cause ambiguous routing. Specific Pod/Service ranges depend on the CNI and cluster setup method, not fixed parameters for every environment.

### 4.2. TCP, UDP, Ports, and Troubleshooting

IP identifies the network destination; **port** directs traffic to the service. TCP supports stateful connections and reliable delivery; UDP does not have a similar guarantee mechanism at the transport layer. HTTP can run over multiple transport/protocol stacks; HTTPS is typically protected with TLS.

When an application is "unreachable", ask in order:

1. Does the domain name resolve to an IP (*DNS*)?
2. Is there a route to the destination IP (*routing* and network policies/firewalls)?
3. Is the service listening on the appropriate address/port (*bind* and *listen*)?
4. Is the connection established, and is TLS valid?
5. What HTTP status does the application return, and is there a backend or readiness issue?

Example probing commands on a machine that already has the tools:

~~~bash
getent hosts example.com
ip route get 1.1.1.1
ss -lnt
curl -v --max-time 5 https://example.com/
~~~

Results depend on the lab network. A failing *curl* command may reflect proxy, DNS, TLS, connectivity, or HTTP issues; read the specific message. Do not automatically interpret every timeout as "Kubernetes is broken."

### 4.3. Kubernetes Networking: Pod, CNI, DNS, Service

Important layers:

- **Node network:** control-plane/worker machines need to communicate according to the deployment model's requirements.
- **Pod network:** Pods receive IPs from the cluster's networking configuration. The **CNI plugin** sets up networking for Pods; routing/overlay details and NetworkPolicy capabilities depend on the plugin.
- **Service:** typically provides a ClusterIP and virtual port for clients to connect to matching backend Pods; the dataplane may be implemented by kube-proxy or another solution.
- **EndpointSlice:** records endpoints used by a Service; when the selector is wrong or backends do not yet qualify to receive traffic, the Service may have no available endpoints.
- **DNS:** the cluster DNS service (commonly CoreDNS) resolves Service names, such as *web.foundations-lab.svc.cluster.local*.
- **Ingress/Gateway/LoadBalancer/NodePort:** mechanisms for bringing external traffic to applications, with additional configuration and infrastructure depending on type. Do not equate a ClusterIP with an Internet-accessible IP.

~~~mermaid
flowchart LR
    C["Client Pod<br/>DNS lookup: web"]
    DNS["Cluster DNS<br/>web.foundations-lab.svc.cluster.local"]
    S["Service web<br/>ClusterIP:80"]
    E["EndpointSlice"]
    P1["Pod web-1:80"]
    P2["Pod web-2:80"]
    C -.->|"name query"| DNS
    DNS -.->|"returns Service IP"| C
    C -->|"HTTP to Service IP:80"| S
    E -.->|"backends"| S
    S --> P1
    S --> P2
~~~

For example, a Service *web* in namespace *foundations-lab* can be accessed using the short name *web* from a Pod in the same namespace; from another namespace, *web.foundations-lab* or the appropriate FQDN is typically used. Another Pod cannot call the application using *localhost:80* unless the application resides in that exact Pod's network namespace.

### 4.4. Three Easily Confused Port Types

| Field or Concept | What Is It About? |
|---|---|
| *containerPort* in Pod spec | Declares the port the container is expected to use; does not automatically publish the port outside the cluster. |
| *port* in Service | The port clients call on the Service address. |
| *targetPort* in Service | The destination port on the backend Pod (or a declared port name). |

For example, if a Service receives TCP on port 80 and forwards to port 8080 on the Pod, then *port: 80*, *targetPort: 8080*. A Deployment with *containerPort: 8080* only describes the container port and does not create a Service.

## 5. YAML: Declaring Resources So Kubernetes Understands Them Correctly

### 5.1. Syntax Principles

YAML expresses structure through **indentation with spaces**. Consistently use two spaces per level, avoiding tabs; *-* creates a list item and *:* separates a key from its value.

~~~yaml
app:
  name: web
  replicas: 2
  enabled: true
  ports:
    - 80
    - 443
  tags:
    team: learning
    tier: frontend
  description: |
    Sample application.
    The second line is preserved when parsed.
~~~

Practical notes:

- *replicas: 2* is a number; *enabled: true* is a boolean; *"true"* is a string. Kubernetes fields have defined data types and cannot be substituted arbitrarily.
- Quote values intended as strings that YAML might misinterpret, such as *"yes"*, *"on"*, numbers with leading zeros, or environment variables holding string boolean values.
- Use *#* for comments; *---* separates multiple YAML documents in the same file.
- Syntactically valid YAML **is not necessarily valid against the Kubernetes schema**: wrong field names, wrong data types, or mismatched selectors will still cause errors or create unexpected workloads.

Common mistake example:

~~~yaml
# WRONG: labels is at the wrong indentation level for metadata
metadata:
  name: web
labels:
  app: web
~~~

To place labels on the object itself, write:

~~~yaml
metadata:
  name: web
  labels:
    app: web
~~~

### 5.2. Kubernetes Object Skeleton

Most Kubernetes object manifests contain the following fields:

| Field | Role |
|---|---|
| *apiVersion* | API group and version of the object type, e.g., *apps/v1*. |
| *kind* | Object type, e.g., Deployment, Service, ConfigMap. |
| *metadata* | Name, namespace, labels, annotations, and identifying information. |
| *spec* | Declared desired state. |
| *status* | Observed state updated by Kubernetes components; usually not written manually when creating resources. |

Labels are key–value pairs for categorizing/grouping objects; Services and controllers can use a **selector** to pick Pods. Namespaces help group API resources, but are not an absolute security boundary without RBAC and appropriate policies.

### 5.3. Complete Manifest: Deployment and Service

Example creating two Nginx Pods and an internal Service. Before applying, create the *foundations-lab* namespace; the lab must run on a test cluster where you have permission to operate.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: foundations-lab
  labels:
    app: web
spec:
  replicas: 2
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
          image: nginx:stable
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: foundations-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

Reading the relationships in the manifest:

1. *Deployment.spec.replicas: 2* requests two Pods; it does not assert that two Pods are immediately Ready.
2. *spec.selector.matchLabels.app: web* must match the labels in *spec.template.metadata.labels*. For a Deployment, the selector cannot be arbitrarily changed after creation.
3. *Service.spec.selector.app: web* finds Pods in the same namespace with matching labels; it does not point to the Deployment by name.
4. *readinessProbe* indicates whether the application is ready to receive traffic; an application can be Running before it is Ready.
5. *requests* helps the scheduler evaluate resources; *limits* constrains resource usage via runtime/kernel mechanisms. Unit *m* is used for CPU, and *Mi* is used for memory.
6. The *nginx:stable* tag is suitable for illustration, but may point to different images over time. For environments requiring strict reproducibility, use a controlled version or digest.

## 6. Hands-On Practice by Readiness Level

### Exercise A — Inspecting a Host, No Cluster Needed

On a Linux machine you are permitted to inspect:

~~~bash
cat /etc/os-release
uname -r
id
free -h
df -h
ip -br address
ip route
ss -lnt
~~~

Make a small table recording: distribution/kernel, current privileges, available RAM, free disk space, primary IP, default gateway, and listening ports. If a command is unavailable, find an equivalent tool on that distribution; there is no need to change machine configuration.

### Exercise B — Observing DNS and HTTP, No Cluster Needed

~~~bash
getent hosts example.com
curl -I --max-time 5 https://example.com/
~~~

Ask yourself: if *getent* does not return an address, which error category should be checked? If an IP is returned but the HTTPS connection fails, should you check routing, proxy, firewall, TLS, or the target service next? If HTTP returns 403/404, is network connectivity necessarily broken?

### Exercise C — Reading and Deploying YAML on a Lab Cluster

**Preparation:** have an appropriate kubeconfig, *kubectl*, and a cluster for learning. Save the manifest in section 5.3 as *web.yaml* on your practice machine.

Before creating resources, confirm you are connected to the right cluster:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps --namespace=foundations-lab
~~~

Permission checks against a namespace that does not yet exist may be informational only and depend on cluster policy; if you lack permissions, ask an administrator to provision a lab namespace or practice in an allowed namespace.

If you have permission to create the namespace:

~~~bash
kubectl create namespace foundations-lab
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n foundations-lab get deployments,pods,services -o wide
kubectl -n foundations-lab rollout status deployment/web
~~~

*kubectl diff* may return a non-zero exit code when it detects differences; that is not necessarily an execution error. In some environments, *diff* requires API access and corresponding permissions. If Pods are not Ready, inspect *kubectl describe pod* and *kubectl get events* before changing configuration.

Observe labels, selectors, and endpoints clearly:

~~~bash
kubectl -n foundations-lab get pods --show-labels
kubectl -n foundations-lab get service web -o yaml
kubectl -n foundations-lab get endpointslices -l kubernetes.io/service-name=web
kubectl -n foundations-lab describe deployment web
~~~

A *ClusterIP* Service is normally not directly accessible from the Internet. To test locally, run on a machine with *kubectl*:

~~~bash
# Terminal 1: keep this command running
kubectl -n foundations-lab port-forward service/web 8080:80

# Terminal 2:
curl -I http://127.0.0.1:8080/
~~~

If port 8080 is already in use, replace it with another local port. *port-forward* requires a reachable API server and a suitable backend Pod; it is for diagnostics/labs and does not replace a production service exposure mechanism.

Try changing the desired state:

~~~bash
kubectl -n foundations-lab scale deployment/web --replicas=3
kubectl -n foundations-lab rollout status deployment/web
kubectl -n foundations-lab get pods
kubectl -n foundations-lab get deployment web -o yaml
~~~

Compare *spec.replicas* and *status.readyReplicas*. If three replicas are not reached, read the Pending/NotReady reason first. When finished, stop *port-forward* with Ctrl+C, then delete only the lab namespace if you created it yourself and there are no other workloads to keep:

~~~bash
kubectl delete namespace foundations-lab
~~~

## 7. Quick Layered Diagnostic Workflow

An error displayed in Kubernetes can originate from Linux, image, runtime, networking, YAML, or API permissions.

| Symptom | First Layer to Check | Suggested Commands/Observations |
|---|---|---|
| Cannot invoke *kubectl* or reach API server | kubeconfig, context, network, TLS, API server | *kubectl config current-context*, *kubectl cluster-info* |
| Cannot create/update objects even though API responds | RBAC, admission, schema | *kubectl auth can-i*, messages from *kubectl apply* |
| Pod Pending | Scheduling, requests, taints, volumes | *kubectl describe pod*, latest events |
| ImagePullBackOff | Image/registry/DNS/authentication | *kubectl describe pod*, image name, imagePullSecrets |
| CrashLoopBackOff | Application process, startup command, config, probes | *kubectl logs POD*, *kubectl logs POD --previous*, *kubectl describe pod* |
| Container Running but Pod not Ready | Readiness probe, application, dependencies | *kubectl describe pod*, application logs |
| Service does not route traffic to Pod | Selector, EndpointSlice, readiness, targetPort, NetworkPolicy/CNI | *kubectl get pods --show-labels*, *kubectl get endpointslices*, check ports |
| Node NotReady | Kubelet, runtime, node resources or networking | *kubectl describe node*; if permitted, view *journalctl -u kubelet* |

When debugging, go from **specific error message → Kubernetes resources → node/runtime → networking and application**. Keep the commands run, timestamps, and relevant error messages; avoid posting credentials or full sensitive configurations.

## 8. Readiness Checklist for Cluster Setup Lessons

Before the next lab, check yourself on:

- [ ] I know how to determine the Linux distribution, kernel version, CPU/RAM/disk, and my permissions.
- [ ] I distinguish Linux namespaces, cgroups, and Kubernetes Namespaces.
- [ ] I understand that an image differs from a container, a container differs from a Pod, and kubelet works with the runtime via CRI.
- [ ] I can read IPs, subnets/CIDRs, default routes, DNS, and TCP ports; I understand *localhost* is per network namespace.
- [ ] I know Pod IPs can change, Services provide stable access points, and selectors must match Pod labels.
- [ ] I can read YAML with *apiVersion*, *kind*, *metadata*, *spec*; I know *status* is observed state and check proper data types/indentation.
- [ ] I verify *kubectl current-context* and namespace before running create/delete commands.
- [ ] I know to start with *get*, *describe*, *logs*, and *events* to diagnose rather than blindly editing configuration.

### Self-Check

1. Why can two containers in the same Pod communicate via *localhost*, while two Pods on the same node cannot do so by default?
2. A Deployment requests four replicas, but only two Pods are Ready. Which number is desired state, which is observed state, and which layer should be checked first?
3. A Service on port 80 targeting a Pod running an application on port 8080 needs what values for *port* and *targetPort*? Why is *containerPort* alone not enough?
4. *kubectl* reports Forbidden when creating a Deployment. Is this a sign of a YAML error, a network error, or what kind of authorization error? Which command do you use to confirm?
5. At which stage in the container lifecycle does a Pod in ImagePullBackOff differ from CrashLoopBackOff?
6. Why should you check *kubectl config current-context* before using *kubectl delete*? What can happen when two networks have overlapping CIDRs?

**Summary:** Linux is the execution layer; containers package and run applications; networking creates paths between workloads; YAML represents desired state. Mastering these four foundations helps learners build clusters with control, deploy/update workloads properly, and isolate Kubernetes issues based on evidence.
