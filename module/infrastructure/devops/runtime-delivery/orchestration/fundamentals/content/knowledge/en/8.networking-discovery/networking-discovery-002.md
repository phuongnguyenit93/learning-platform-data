# Stable Service Identity When Replicas Change Location or Address

## The Problem with Pod Addresses

In Kubernetes, a Pod is a workload execution unit with a relatively short lifecycle. When a Deployment scales replicas up or down, Pods may be created or deleted. When a node fails, a replacement Pod may be scheduled onto another node and receive a new IP address. Therefore, a Pod's IP address is not a long-lived identity for other components to store statically in configuration.

Suppose a frontend application needs to call three replicas of the catalog API. If the frontend hardcodes each Pod's IP, every time a Pod is replaced, the operations team has to update the frontend configuration. This approach is error-prone and tightly couples components to current deployment locations.

Kubernetes solves this problem with a **Service**. A Service provides a stable access point for a group of Pods, typically selected using a label selector. When Pods change, the set of endpoints behind the Service is updated; clients continue calling the same Service name and address.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how Services decouple service identity from the lifecycle and address of individual Pods. This mechanism forms the foundation for service discovery, replica scaling, self-healing, and application deployment on a cluster.

## Services Provide a Stable Identity

A Service is an API object that describes how to access a group of endpoints. For a standard ClusterIP Service, Kubernetes allocates a virtual IP address that remains stable for the lifecycle of the Service object. Clients send traffic to this address; the cluster's data plane forwards traffic to an eligible endpoint in the target Pod group.

A Service can be identified by:

- The Service name within a namespace, such as **catalog**.
- The full DNS name, such as **catalog.shop.svc.cluster.local** in a cluster using the default DNS domain **cluster.local**.
- The ClusterIP, if a client needs to use the virtual IP address instead of DNS.

The full DNS name has the form:

~~~text
<service-name>.<namespace>.svc.<cluster-domain>
~~~

The cluster domain may be configured differently depending on the environment. Within the same namespace, clients usually only need to call the short name such as **catalog**. When calling a Service in another namespace, specify the namespace, such as **catalog.shop** or the full DNS name.

A Service keeps its access identity intact when the underlying Pods change. The virtual IP address is typically stable for the Service's lifecycle; if you delete a Service and create a new one, a different IP may be allocated. Therefore, applications should rely on the Service's DNS name rather than hardcoding the ClusterIP.

A Service does not create Pods, maintain replica counts, or schedule workloads. A Deployment or another controller manages the number of Pods; the Service provides a way to locate and reach existing endpoints.

## How a Service Finds Target Pods

A Service typically uses a **selector** to match Pods by label. Each Pod carries labels declared by its workload's template. The Service compares its selector against Pod labels and determines which Pods belong to the target group.

For example, a Deployment creates Pods with the label **app: catalog**. A Service with a selector matching that same value will select those Pods. When a new Pod is created with matching labels, it can become an endpoint of the Service once it meets readiness conditions. When a Pod is deleted, the corresponding endpoint is removed from the target set.

~~~mermaid
flowchart TD
    Client[Frontend or client] --> Name[DNS name: catalog.shop]
    Name --> Service[Service: stable ClusterIP]
    Service --> DataPlane[Cluster data plane]
    DataPlane --> E1[Pod catalog - endpoint 1]
    DataPlane --> E2[Pod catalog - endpoint 2]
    DataPlane --> E3[Pod catalog - endpoint 3]
    Controller[Deployment / ReplicaSet controller] --> E1
    Controller --> E2
    Controller --> E3
    Controller -. Pod replaced .-> NewPod[New Pod with new IP]
    NewPod --> DataPlane
~~~

The diagram illustrates the logical relationship. Clients continue using the Service name, while the endpoint set is updated by the system as Pods are created, deleted, or change state.

Deployment and Service example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
  type: ClusterIP
~~~

In this example:

- The Deployment maintains three Pods with the label **app: catalog**.
- The Service selects Pods carrying that label.
- Clients access the Service on port 80.
- Traffic is forwarded to the Pod port named **http**, corresponding to containerPort 8080.
- The readiness probe helps determine whether a Pod is ready to receive traffic.

The selector must match the actual labels on the Pods. If a key or value is mistyped, the Service may have no endpoints even though Pods are in the Running state. The Deployment selector labels and Pod template labels must also be designed consistently so the controller manages the intended set of replicas.

## EndpointSlice Updates the Endpoint Set

Kubernetes uses **EndpointSlice** to represent the endpoints behind a Service. An EndpointSlice contains endpoint addresses, ports, and associated conditions. A Kubernetes controller watches Services and Pods, then creates or updates the corresponding EndpointSlices.

When Pods are added, deleted, or change readiness state, the endpoint set is updated so the data plane knows which targets can receive traffic. EndpointSlice splits the endpoint list into multiple slices so the system manages it more efficiently when a Service has many Pods.

You can inspect Services and EndpointSlices with:

~~~bash
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl describe service catalog -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog
~~~

In an EndpointSlice, the **addresses** field holds the endpoint addresses; the **ports** field describes target ports; **conditions** indicate states such as ready, serving, or terminating. Clients and the data plane use this information according to the cluster's implementation.

For standard Services, unready endpoints are typically excluded from the traffic-receiving target set. The **publishNotReadyAddresses** flag can alter the behavior of publishing unready endpoints, commonly used for certain discovery patterns that need to see members before they become Ready. Enable this option only when the application has a clear reason and handles endpoint readiness itself.

Do not confuse EndpointSlice with a standalone load balancer. It is data describing the endpoints. Actual packet forwarding is performed by the cluster's data plane.

## DNS in Service Discovery

Kubernetes typically implements internal DNS via CoreDNS. When a Service is created, cluster DNS provides corresponding records so Pods can locate the Service by name.

For a ClusterIP Service, the standard DNS name resolves to the Service's ClusterIP. Clients send requests to that virtual IP; the data plane selects an eligible endpoint. For a headless Service, DNS returns the addresses of the endpoints rather than a single ClusterIP used as a shared access point.

Examples:

| Name queried | Scope | Meaning |
| --- | --- | --- |
| **catalog** | Same namespace | Short name of the catalog Service in the current namespace |
| **catalog.shop** | Cluster-wide | Service catalog in the shop namespace |
| **catalog.shop.svc.cluster.local** | Cluster-wide | Full DNS name under the default cluster domain |
| **database.data.svc.cluster.local** | Cluster-wide | Service database in the data namespace |

When an application calls **catalog.shop**, DNS looks up the Service in the **shop** namespace. If the name fails to resolve, check whether the Pod has proper DNS configuration, the Service exists, the namespace is accurate, and cluster DNS is functioning.

A Service with named ports can also provide DNS SRV records. This is useful when clients need to discover a service's port and protocol rather than just retrieving an IP address.

DNS caching can cause a client to keep old results for a period of time. Applications must handle connection errors and re-resolve when appropriate; do not assume DNS updates instantaneously across every client or runtime.

## Distinguishing port, targetPort, and nodePort

In a Service, the three port fields serve different roles:

- **port** is the port clients use to access the Service.
- **targetPort** is the port on the endpoint Pod to which the Service forwards traffic. It can be a port number or a port name declared in the container.
- **nodePort** is the port opened on nodes for NodePort or LoadBalancer Services in applicable configurations.

For example, a client calls the Service over TCP port 80, while the application in the Pod listens on port 8080. The Service then declares **port: 80** and **targetPort: 8080**. Clients do not need to know the internal port of individual Pods as long as the Service keeps its port contract stable.

Using a port name such as **http** can make manifests easier to read and reduce duplicated port numbers. The port name must match the port declared in the Pod template.

## Service Types and Access Scopes

### ClusterIP: Internal Cluster Access

ClusterIP is the default Service type. It provides a virtual IP address for workloads inside the cluster to call the service. This is the common choice for communication among frontends, APIs, workers, and internal services.

ClusterIP does not expose a service to the Internet on its own. For external user access, you can use Ingress or Gateway API, LoadBalancer, or an edge component suited to the cluster architecture.

### NodePort: Opening a Port on Nodes

NodePort opens a port on the IP addresses of nodes so external traffic can enter the Service. The data plane forwards traffic from the node port to the Service's endpoints. NodePort is often used in environments needing a simple entry point or as a building block for external load balancing solutions.

NodePort does not provide domain names, TLS, or HTTP routing by hostname/path on its own. Those capabilities require an appropriate gateway or proxy layer.

### LoadBalancer: Integrating an External Load Balancer

A LoadBalancer Service requires the cluster environment to provision an external address or load balancer. Feasibility depends on the cloud provider, a bare-metal load balancer controller, or platform integration.

External clients access the provisioned address; traffic is then forwarded to the Service's endpoints according to the configuration. LoadBalancer is suitable when a network entry point outside the cluster is needed for a specific service.

### ExternalName: DNS Alias for an External Name

ExternalName creates a CNAME record pointing to an external hostname. It does not allocate a ClusterIP and does not create a forwarding proxy like a standard selector-based Service. Clients must support CNAME resolution and be able to connect to the target hostname. When used for HTTPS services, consider hostname, TLS certificate, and SNI requirements.

## Headless Service: Discovering Individual Endpoints

A headless Service is declared with **clusterIP: None**. It does not provide a virtual ClusterIP to distribute traffic. Instead, DNS returns the addresses of the endpoints belonging to the Service.

A headless Service is suitable when clients need to know each member of a group, such as database nodes, brokers, or workloads with stable identities. It is commonly used alongside StatefulSets.

Example of a headless Service for a StatefulSet:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peer
  namespace: data
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: peer
      port: 7000
      targetPort: peer
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: data
spec:
  serviceName: database-peer
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: registry.example.com/data/database:v1.0.0
          ports:
            - name: peer
              containerPort: 7000
~~~

With the appropriate configuration, a StatefulSet creates Pods with stable identities such as **database-0**, **database-1**, and **database-2**. DNS can provide per-Pod names, for example **database-0.database-peer.data.svc.cluster.local**. This name is tied to the Pod identity and governing Service, independent of the Pod's current IP.

A headless Service does not load balance across Pods on its own. Clients receive the endpoint addresses and choose members according to the application's protocol or logic. This is an important difference from a standard ClusterIP Service.

If unready endpoints also need to be published so members can find one another during bootstrap, consider **publishNotReadyAddresses: true**. This changes endpoint publication behavior; the application must distinguish between initializing members and members ready to serve requests.

## Services Without Selectors

Standard Services use selectors to choose Pods inside the cluster. However, you can create a Service without a selector when you want to provide a stable name for a system outside Kubernetes, or when endpoints are managed manually.

In this case, an operator or external controller must create the corresponding EndpointSlice and associate it with the Service according to Kubernetes conventions. This approach is useful when gradually migrating a legacy system into the cluster or when applications need to reach a database outside Kubernetes.

Do not leave a selector empty expecting the Service to discover endpoints automatically. A valid EndpointSlice and a mechanism to update addresses when external endpoints change are required.

## How Traffic Is Forwarded to Endpoints

With a ClusterIP Service, a client typically goes through the following steps:

1. The application resolves the Service name via DNS and receives the ClusterIP.
2. The client opens a connection to the ClusterIP and Service port.
3. The data plane on the node processes the traffic and selects an eligible endpoint from the published endpoint set.
4. Traffic is forwarded to the target Pod's IP and port.
5. The Pod handles the connection and returns data to the client.

In many clusters, kube-proxy installs forwarding rules to implement Services. Some platforms use an alternative data plane, such as an eBPF-based solution. Implementation details vary, but the Service contract remains providing a stable access point and forwarding traffic to eligible endpoints.

Service load balancing typically selects endpoints at the connection or network flow level. An open TCP connection may stay pinned to one Pod for the duration of the connection. Therefore, a Service does not guarantee that every HTTP request over the same connection is redistributed across Pods. If per-request distribution, HTTP content routing, or smart retries are needed, add an appropriate proxy, service mesh, or gateway.

Applications must also handle open connections to Pods being terminated. During rollouts or node failures, connections may be reset or time out. Clients should implement timeouts, bounded retries, backoff, and safe handling of repeated requests.

## Services, Readiness, and Replica Scaling

A Service can exist before any Pod endpoints exist. For example, an operator creates the Service before the Deployment; DNS and ClusterIP may already exist, while there are no endpoints yet to receive traffic.

When the Deployment creates Pods, the controller updates EndpointSlices based on Pod labels and status. The readiness probe helps kubelet determine whether a container is ready to accept requests. Unready Pods are generally not used as normal serving endpoints. Once a Pod becomes Ready, its endpoint can be added to the target set.

When scaling a Deployment from three to five replicas, two new Pods are created and join the endpoint group once ready. When scaling down or replacing Pods, corresponding endpoints are updated. Clients keep calling the same Service name throughout.

A readiness probe should check conditions that reflect actual serving capability, such as whether the application has opened its port and completed required initialization. Avoid overly deep checks of every dependency if doing so causes Pods to be repeatedly removed from the Service when the application could still partially serve requests. Choose readiness criteria aligned with the service contract.

## Troubleshooting When a Service Is Unreachable

When a client cannot call a Service, check step by step from name resolution to endpoints and network paths:

1. Does the Service exist in the correct namespace?
2. Does DNS resolve the Service name?
3. Does the Service selector match the Pod labels?
4. Does the EndpointSlice contain the expected Pod addresses?
5. Are the Pods Ready and is the application listening on the right targetPort?
6. Is a NetworkPolicy, firewall, or the data plane blocking traffic?
7. Is the application responding on the expected protocol and port?

Useful commands:

~~~bash
# Check Services and ClusterIP
kubectl get svc -n shop
kubectl describe svc catalog -n shop

# Check Pod labels and selector
kubectl get pods -n shop --show-labels
kubectl get svc catalog -n shop -o yaml

# Check EndpointSlice
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog -o yaml

# Check Pod readiness status
kubectl get pods -n shop -o wide
kubectl describe pod <pod-name> -n shop

# Test DNS from a Pod with appropriate tools
kubectl exec -n shop <client-pod> -- nslookup catalog.shop.svc.cluster.local
~~~

Common symptoms:

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| DNS fails to resolve the Service name | Wrong name or namespace, cluster DNS error, inappropriate Pod DNS config | Check the Service, CoreDNS, and Pod DNS config |
| Service has a ClusterIP but no endpoints | Selector does not match labels, Pods do not exist or are not Ready | Check selector, labels, and EndpointSlice |
| Endpoint has addresses but connection times out | NetworkPolicy, routing, firewall, or data plane issue | Check policies, CNI, and inter-node connectivity |
| Connection refused | Application is not listening on targetPort or wrong protocol | Check ports, application logs, and container config |
| Only some clients see errors | DNS cache, source-based network policy, session affinity, or different network paths | Compare DNS, connection sources, and client configuration |

If Pods are running but not Ready, examine the readiness probe and application logs. If the Service has no endpoints, checking the ClusterIP alone is not enough to identify the cause.

## Service Discovery Design Principles

- Use a Service so clients access a group of Pods by a stable name instead of hardcoding Pod IPs.
- Use clear selectors consistent with Pod template labels.
- Use EndpointSlice to observe the actual endpoint set and readiness conditions.
- Use short DNS names within the same namespace and full DNS names when calling services in other namespaces.
- Choose ClusterIP for internal communication, headless Service when clients need to discover individual endpoints, and NodePort/LoadBalancer or Gateway for external access needs.
- Use readiness probes that reflect serving capability and verify endpoint update flows during scaling or rollouts.
- Understand port and targetPort clearly to avoid pointing the Service to the wrong application port.
- Design timeouts, retries, and connection error handling because endpoints and Pods can change while clients are active.
- Use ExternalName or selectorless Services only when you clearly understand how DNS and endpoints are managed.

A Service creates a stable identity layer between clients and workload replicas. Pods can be recreated, moved across nodes, or change IPs while clients keep calling the same service name. By combining Services, EndpointSlices, DNS, and readiness, Kubernetes helps applications find one another and maintain communication throughout scaling, updates, and self-healing.
