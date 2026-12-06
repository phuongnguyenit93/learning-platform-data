# ClusterIP Services for Internal Communication

## 1. Why Do Applications in Kubernetes Need ClusterIP?

A `checkout` API needs to call a `catalog` API. You deploy `catalog` using a Deployment with three Pods and see that all three have different Pod IP addresses. When the Deployment updates its image, old Pods are replaced and new Pods may receive **different IPs**. If `checkout` hardcodes a Pod IP, it will easily fail after a rollout, node change, or Pod crash.

Kubernetes solves backend discovery with a **Service**. With type **`ClusterIP`**, a Service provides a **stable logical IP address inside the cluster's service network**, along with a **DNS name** so clients call by name instead of tracking individual Pods:

```text
checkout Pod
    |
    | HTTP/TCP to catalog:80
    v
Service catalog (ClusterIP: <Service virtual IP>)
    |
    +--> catalog Pod A:8080
    +--> catalog Pod B:8080
    +--> catalog Pod C:8080
```

Individual Pods may appear, be replaced, or lose readiness, yet **the Service name and ClusterIP do not depend directly on any specific Pod's address**. The endpoints behind the Service are updated by controllers according to actual workload state.

This lesson belongs to the **Services and DNS** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It helps you apply Kubernetes orchestration from Pods and Deployments to Services, networking, scheduling, RBAC, and autoscaling—deploying, updating, monitoring, and troubleshooting under **desired state** and safe operational principles.

After this lesson, you will be able to:

1. Accurately explain **ClusterIP, Pod IP, Service DNS, selectors, and EndpointSlices**.
2. Write a ClusterIP Service with the right `port`, `targetPort`, and `selector`, and understand how a Service forwards connections to Pods.
3. Call Services via DNS within the same namespace and across namespaces without assuming the cluster domain is always `cluster.local`.
4. Distinguish between a Service existing and **actual serving capability** when Pods are unready or endpoints are absent.
5. Distinguish ClusterIP from Headless, NodePort, LoadBalancer, and other access mechanisms.
6. Run a lab with a two-replica Deployment, a Service, and a client Pod; observe DNS, EndpointSlices, traffic, and a backendless interval.

## 2. ClusterIP Is a Virtual Address, Not a New Pod

### 2.1. Which Component Actually Processes Requests?

A `ClusterIP` Service is an **API object** describing a logical entry point for backends. Kubernetes allocates `spec.clusterIP` from the cluster's configured Service IP range. It is normally **not** a new interface on a Pod, not an HTTP process listening inside a special container, and there is no standalone Service container.

The typical flow:

1. A Deployment or other controller creates backend Pods with matching labels.
2. The Service's `spec.selector` matches Pods in the same namespace.
3. The **EndpointSlice controller** creates/updates related EndpointSlices containing addresses and readiness states of endpoints serving the Service.
4. The **service dataplane** component on each node routes or forwards traffic sent to `ClusterIP:port` to an eligible endpoint. Clusters may use `kube-proxy` with iptables/nftables/IPVS or an alternative such as CNI/eBPF, depending on setup.
5. The backend Pod receives the connection on its **Pod IP** and `targetPort`, processes the request, and replies over the cluster network.

```mermaid
flowchart LR
    C["Client Pod"] -->|DNS catalog| DNS["Cluster DNS"]
    DNS -->|Returns ClusterIP| C
    C -->|"TCP to ClusterIP:80"| VIP["Service dataplane"]
    SVC["Service: selector app=catalog"] --> ESC["EndpointSlice controller"]
    PODS["Pods catalog-1/2/3"] --> ESC
    ESC -->|Addresses + conditions| VIP
    VIP -->|"PodIP:8080"| PODS
```

The diagram separates the **control plane (Service, selector, EndpointSlice)** from the **data path (packets/connections)**. In reality, DNS is not in the path of **every packet** once a client has resolved the IP, and exact kube-proxy/CNI structures vary across clusters.

### 2.2. Distinguishing Three Types of IPs

| Address | Belongs To | How Is It Used? | When Can It Change? |
| --- | --- | --- | --- |
| **Pod IP** | Network namespace of a normal Pod | Direct backend and Pod-to-Pod communication | When Pod is recreated, changes node, or rolls out |
| **ClusterIP** | Service object | Stable VIP to reach backends via Service dataplane | Usually stays fixed for Service lifetime; may change if deleted/recreated |
| **Node IP** | Node interface | Node communication, host paths, NodePort/hostNetwork as configured | When node is replaced or network config changes |

**ClusterIP does not replace Pod IPs.** Backends still run inside Pods with the address and port the application actually listens on. The Service simply provides a logical connection point so clients do not need the current Pod list.

**Do not hardcode a ClusterIP in source code** when Service DNS can be used. Allocated IPs can differ across clusters or environments; Service names keep configuration flexible and manageable via manifests/GitOps.

### 2.3. "Internal" Does Not Mean a Security Firewall

A ClusterIP **does not automatically expose a service to the Internet** under normal configurations. However, never claim external hosts can *never* connect to a ClusterIP: certain clusters, VPNs, routes, or node-level paths may allow reachability by network design.

On the other hand, **a Pod inside the cluster is not automatically permitted to call a Service**: NetworkPolicies, firewalls, egress policies, DNS, or the Service dataplane can block traffic. ClusterIP is a **routing and service discovery mechanism**, not an authentication layer or access boundary. Apply appropriate network policies, mTLS/TLS, authentication/authorization, and RBAC for sensitive data.

## 3. Declaring a ClusterIP Service and Reading Its Fields Correctly

A typical Service manifest:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: storefront
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

This is a **complete Service manifest**, yet it only works when eligible backend Pods exist in the `storefront` namespace and their containers actually listen on the right port.

| Field | Role | Operational Note |
| --- | --- | --- |
| `metadata.name` | Service name; forms part of DNS name | Must obey Kubernetes naming rules |
| `metadata.namespace` | Scope where the Service lives | Pods and backend selectors normally share this namespace |
| `spec.type: ClusterIP` | Requests an internal Service VIP | Default type when `type` is omitted |
| `spec.selector` | Selects Pods with matching labels | Wrong labels leave the Service with **no endpoints** |
| `spec.ports[].port` | Port clients call **on the Service** | Need not equal the container process port |
| `spec.ports[].targetPort` | Port on backend Pods | Can be a number or a **port name** in the Pod spec |
| `spec.ports[].protocol` | L4 protocol, usually TCP; UDP/SCTP also supported per environment | Service does not turn TCP into HTTP or terminate TLS |
| `spec.clusterIP` | VIP allocated for the Service | Usually auto-allocated by Kubernetes; view via `kubectl get svc` |
| `spec.sessionAffinity` | Default `None`, or `ClientIP` to maintain affinity by source IP | Does not replace a session store or provide user-level HTTP routing |

### 3.1. `port` and `targetPort` Are Not the Same

Suppose clients must call `catalog:80` while the application listens on `8080`:

```text
Client calls:     catalog:80
Service port:     80
Backend Pod port: 8080
                  ^
                  targetPort
```

The Deployment can declare:

```yaml
containers:
  - name: api
    image: example.invalid/catalog:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP
```

This is only a **container spec snippet** with an illustrative image, not directly runnable. When the Service sets `targetPort: http`, Kubernetes resolves the port name `http` against each matching Pod's configuration. Named ports are useful when a Pod template changes numeric ports between versions while keeping the logical `http` meaning.

**Pitfall:** declaring `containerPort: 8080` only provides metadata for the Pod and references; it **does not start an HTTP server**. The application must actually bind the right address and port. If the process binds only `127.0.0.1:8080` inside the Pod, traffic from the Service arriving at **Pod IP:8080** normally cannot reach the listener.

### 3.2. Multi-Port Services

When exposing multiple ports, name them clearly:

```yaml
ports:
  - name: http
    port: 80
    targetPort: http
    protocol: TCP
  - name: metrics
    port: 9090
    targetPort: metrics
    protocol: TCP
```

Not all traffic should necessarily share one Service. For metrics containing sensitive operational data, consider separate Services/NetworkPolicies, authentication, and appropriate access scopes.

### 3.3. Selector Must Match **Pod Labels**

Suppose the Service uses:

```yaml
selector:
  app: catalog
```

The Pod template must contain:

```yaml
template:
  metadata:
    labels:
      app: catalog
```

**A label in the Deployment's outer `metadata.labels` is not enough** if the Pods themselves carry different labels. The controller selects endpoints by **Pod labels in the namespace**, not by Deployment name, image, or container name.

A Service can also be created **without a selector** with manually managed EndpointSlices for special cases. In this lesson, however, we use a **selector-based** Service, which is automatic and easiest to observe when backed by a Deployment.

## 4. ClusterIP DNS: Which Name Should Clients Use?

Clusters typically run a DNS service, such as CoreDNS, to resolve Service names. A Service `catalog` in namespace `storefront` has a DNS name of the form:

```text
catalog.storefront.svc.<cluster-domain>
```

On clusters using the common default domain `cluster.local`, the name is:

```text
catalog.storefront.svc.cluster.local
```

**Do not assume the domain is always `cluster.local`.** A cluster may be configured with a different domain. Inside a Pod, check `/etc/resolv.conf` or actual DNS configuration when investigating.

| Where Is the Client? | Common Name Used | Why? |
| --- | --- | --- |
| Pod in the **same namespace `storefront`** | `http://catalog:80` | Pod DNS search domains resolve Services in the same namespace |
| Pod in another namespace, e.g., `checkout` | `http://catalog.storefront:80` | Explicitly specifies the Service's namespace |
| Pod needing explicit structure | `http://catalog.storefront.svc:80` | Explicitly shows `service.namespace.svc` |
| FQDN matching real cluster domain | `http://catalog.storefront.svc.cluster.local:80` | Used when the cluster domain is indeed `cluster.local` |

Short names are resolved using `search` and `ndots` in the resolver under the common Pod `dnsPolicy: ClusterFirst`. A Pod using `dnsPolicy: Default`, `None`, or `hostNetwork` can have different DNS behavior; check its spec and `resolv.conf` rather than assuming every Pod shares identical DNS behavior.

### 4.1. Testing DNS from the Right Client Perspective

On a Pod with DNS tools:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web.clusterip-lab.svc
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- cat /etc/resolv.conf
```

These commands are for the Section 8 lab after creating the resources. Replace `LAB_CONTEXT` with your verified context. The normal result for a ClusterIP Service is a single logical Service address, not a list of Pod IPs. On dual-stack clusters, you may see A and/or AAAA records per configuration.

When `nslookup` returns NXDOMAIN or fails to resolve:

1. Verify **the Service exists in the right namespace**.
2. Check the name called by the client, `resolv.conf`, and `dnsPolicy`.
3. Check cluster DNS/`kube-dns` Service, CoreDNS status, or configured DNS provider.
4. If DNS egress is blocked by NetworkPolicy, verify policies allow queries to the DNS server.

**DNS resolving a ClusterIP does not prove backends are Ready.** If a Service exists with no serving endpoints, DNS still resolves normally while connections to the Service fail.

### 4.2. DNS Is Not the Only Service Discovery Mechanism

Kubernetes also provides APIs to read Services and EndpointSlices. However, applications **do not need `get/list/watch services` or `endpointslices` permissions** just to call `http://catalog` via DNS. Calling the API directly for backend discovery requires an appropriate ServiceAccount/RBAC and watch logic; that is a specialized architectural choice.

Kubelet can also inject some Service environment variables at Pod creation time, yet those depend on Pod/Service creation order and do not update dynamically like re-queried DNS. **DNS is the more practical default** for applications needing a stable access point.

## 5. EndpointSlice, Readiness, and What Happens When Backends Disappear?

Service `spec.selector` specifies **Pods eligible by label**. For the dataplane to send traffic to valid backends, Kubernetes maintains **EndpointSlices** linked to the Service, usually via label:

```text
kubernetes.io/service-name: catalog
```

EndpointSlices can contain endpoint addresses, ports, Pod `targetRef`, and conditions such as `ready`, `serving`, and `terminating`. When Pods are unready, deleted, or terminating, the serving endpoint set updates per Kubernetes and dataplane rules.

### 5.1. Three Very Different States

| Scenario | Service and ClusterIP Exist? | Pods Have Matching Labels? | Normal Ready Endpoints Exist? |
| --- | --- | --- | --- |
| Deployment has 2 Ready Pods | Yes | Yes | Usually 2 Ready endpoints |
| 2 new Pods starting, readiness not yet passing | Yes | Yes | May have 0 Ready endpoints yet |
| Deployment scaled to `replicas: 0` | **Yes** | No backend Pods left | **No** |
| Wrong Service selector | Yes | Running Pods exist, **don't match selector** | No selector-backed endpoints |
| Pod Running but readiness fails | Yes | Yes | Normally not selected for new traffic |

Therefore, when requests to a ClusterIP fail, never start by deleting and recreating the Service. Inspect **Pod labels, Pod readiness, EndpointSlices, and ports**.

```mermaid
flowchart TD
    A["Client calls Service DNS"] --> B{"Does DNS resolve?"}
    B -->|No| C["Check DNS, namespace, dnsPolicy"]
    B -->|Yes| D{"Does Service have Ready endpoints?"}
    D -->|No| E["Check selector, Pod labels, readiness, scale"]
    D -->|Yes| F{"Do backend Pods listen on targetPort?"}
    F -->|No| G["Fix bind address/port; check logs/probes"]
    F -->|Yes| H{"Do dataplane/policy/routes permit?"}
    H -->|No| I["Check NetworkPolicy, kube-proxy/CNI, nodes"]
    H -->|Yes| J["Check application/TLS/HTTP errors"]
```

### 5.2. Readiness Does Not Automatically Make an Application Healthy

A readiness probe tells kubelet when a Pod can accept traffic. Example:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 3
  timeoutSeconds: 2
  failureThreshold: 3
```

This is an **illustrative container spec snippet**; `/ready` must exist in the real app. If readiness fails, the Pod can stay `Running` with `Ready=False`, and the Service normally stops sending new requests to it.

Settings such as `publishNotReadyAddresses` on a Service change publication of unready endpoints; this is meant for stateful peer discovery, **not as a fix for failing web API readiness**. When a Pod is `terminating`, EndpointSlice carries additional conditions; never assume an endpoint still listed in YAML always receives new requests.

### 5.3. A Service Does Not Guarantee Zero Downtime

Suppose you update a Deployment and all old Pods stop being Ready before new Pods finish starting. The Service still has a ClusterIP and DNS still resolves, yet **zero Ready backends exist**. Requests may hit connection refused, timeouts, `503` errors from intermediate proxies, or other symptoms depending on the dataplane/client.

A Service **does not add extra replicas on its own, start processes, or ensure every request retries cleanly**. Reducing disruption requires multiple replicas, accurate readiness, appropriate RollingUpdate settings, `maxUnavailable` bounds, sufficient capacity, graceful shutdown, and client retries/backoff.

## 6. How Does ClusterIP Load Balance?

A ClusterIP Service typically distributes **L4 connections/flows** across eligible endpoints. **It does not balance every HTTP request by default:**

- A TCP keep-alive connection can send many HTTP requests to the same backend.
- Dataplane connection tracking maintains a mapping for the lifetime of a connection.
- Endpoint selection algorithms and actual distribution depend on the implementation, affinity settings, topology, connection counts, NetworkPolicies, and endpoint states.
- Sending 8–10 requests will not necessarily hit both backends, even when the Service works properly.

### 6.1. `sessionAffinity` and Advanced Options

Default is `sessionAffinity: None`. You can configure:

```yaml
spec:
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
```

This is an **illustrative Service spec snippet**, not a standalone manifest. `ClientIP` attempts to keep traffic from a given client IP routed to the same backend for the configured window; it does not equate to user-login or cookie-based session pinning. NAT/proxies can cause many clients to share the same observed source IP.

For stateful sessions, use an external session store or design statelessly where possible; do not rely on affinity to preserve session data when a Pod is replaced.

### 6.2. `internalTrafficPolicy` and Topology

Supported Kubernetes versions allow `internalTrafficPolicy: Local` on a Service to restrict internal traffic to endpoints **on the same node** within its scope. This can reduce cross-node forwarding, yet **if the source node has no eligible local endpoint, traffic can fail** even when Ready endpoints exist on other nodes.

Do not add this policy to a normal API just because it sounds "faster"; you must understand node-local behavior, Pod placement, and replica counts. For the lab, keep the default setting so the Service can use eligible backends across any nodes.

### 6.3. Services Are L4; Applications Still Need TLS and Error Handling

ClusterIP does not automatically:

- Understand HTTP paths or headers, or perform L7 routing like `/api`.
- Terminate TLS, validate JWTs, or authenticate users.
- Automatically fix application 500 errors.
- Guarantee idempotent retries or exactly-once delivery.
- Keep existing connections alive when a backend is replaced.

When HTTP routing, TLS termination, or L7 policies are needed, evaluate Ingress, Gateway API, or a service mesh per architecture. ClusterIP Services can still act as the backend layer inside those systems.

## 7. ClusterIP vs. Headless, NodePort, LoadBalancer, and ExternalName

| Service Type | Key Characteristic | Typical Purpose |
| --- | --- | --- |
| **ClusterIP** | Allocates an in-cluster VIP and routes via Service dataplane | Internal communication between apps/Pods |
| **Headless** (`clusterIP: None`) | No VIP allocated; DNS typically returns eligible endpoint addresses | Per-Pod discovery, especially for StatefulSets |
| **NodePort** | Exposes a port on nodes, normally backed by Service endpoints | Access via `NodeIP:NodePort` in suitable network models |
| **LoadBalancer** | Requests an external controller/LB per cluster/cloud capabilities | Provides an entry point via a managed load balancer |
| **ExternalName** | DNS CNAME alias to an external name; no standard selector backends | Maps a Service name to another DNS name |

`Headless` is a Service with `clusterIP: None`, not a `spec.type` value called "Headless." With a StatefulSet, a headless Service supports stable per-ordinal Pod DNS names. Meanwhile, **ClusterIP** fits when clients only want to call one API name without caring about individual replicas.

**Never confuse "internal ClusterIP" with "NetworkPolicy security."** NodePort/LoadBalancer control exposure paths; even seemingly "internal" services still require authentication, authorization, TLS, and network policies commensurate with data sensitivity.

### Choosing the Right Option: Examples

- `checkout` calling `catalog` inside the same cluster: **ClusterIP** via `http://catalog.storefront`.
- `prometheus` discovering individual StatefulSet replicas: consider a **headless Service** if the app/protocol requires member addresses.
- External clients calling a web API: consider **Gateway/Ingress/LoadBalancer** per exposure policy rather than trying to make a ClusterIP directly public.
- External DNS-managed service: `ExternalName` only creates a DNS alias; check TLS hostname verification and resolution behavior.

## 8. Lab: Creating a ClusterIP Service for a Two-Replica Deployment

### 8.1. Goals and Safety Boundaries

This lab creates a **Deployment `echo-web` with two HTTP Pods**, a **ClusterIP Service `echo-web`**, and a **client Pod `dns-client`** in a dedicated namespace. Each server Pod returns its own Pod name. You will:

1. Resolve DNS `echo-web` to its ClusterIP.
2. Send requests from the client Pod to the Service and directly to a Pod IP.
3. Inspect EndpointSlices showing the corresponding Ready backends.
4. Intentionally scale the Deployment to **0 replicas in the lab namespace** to prove the Service still exists without endpoints, then restore to 2 replicas.

**Run only on kind/minikube or an isolated test cluster**—never on production or a namespace containing someone else's workloads. `LAB_CONTEXT` is a required placeholder to replace with a verified context. The lab needs no host permissions, `privileged`, `hostPort`, or NetworkPolicy changes, and creates no LoadBalancer, PVC, or Secret.

### 8.2. Check Context and Namespace

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace clusterip-lab
```

If the last command returns `NotFound`, the namespace does not exist yet, which is normal. If `clusterip-lab` is already used by someone else, choose another namespace name and update **every** manifest and command consistently. Never delete an existing namespace just to claim its name.

### 8.3. Manifest for Namespace, Deployment, Service, and Client Pod

Save the following as `clusterip-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: clusterip-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo-web
  namespace: clusterip-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: echo-web
  template:
    metadata:
      labels:
        app: echo-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        fsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              printf 'responded-by=%s\n' "$POD_NAME" > /www/index.html
              exec httpd -f -p 0.0.0.0:8080 -h /www
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: web-content
              mountPath: /www
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-content
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-web
  namespace: clusterip-lab
spec:
  type: ClusterIP
  selector:
    app: echo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: clusterip-lab
  labels:
    role: lab-client
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Design explanation:**

- The `web` container runs BusyBox HTTP server listening on `0.0.0.0:8080` to accept traffic on the **Pod IP**, not just loopback.
- The Downward API injects `metadata.name` into `POD_NAME`, so each Pod writes its own name to `/www/index.html`. This is **non-secret** lab data used to identify which backend answered.
- `emptyDir` at `/www` gives a writable directory for the container using `readOnlyRootFilesystem: true`. `fsGroup: 65534` grants the non-root process write permissions under standard Linux volume ownership.
- The Service exposes `port: 80` while `targetPort: http` resolves to container port **8080**. Clients calling the Service **do not** specify port 8080.
- Label `app: echo-web` in the **Pod template** matches `spec.selector` on the Service, allowing Kubernetes to auto-create EndpointSlices.
- Both server and client Pods run unprivileged, mount no API token, and request minimal resources appropriate for an isolated lab. These values are **not production resource recommendations**.

On clusters with different admission policies, check Events and Pod Security before adjusting; never enable `privileged` or `hostNetwork` just to force the lab to run. Image `busybox:1.36` is for learning; strict reproducible environments should pin verified digests.

### 8.4. Deploy Workloads and Inspect the Service VIP

```bash
kubectl --context LAB_CONTEXT apply -f clusterip-lab.yaml
kubectl --context LAB_CONTEXT -n clusterip-lab rollout status deployment/echo-web --timeout=180s
kubectl --context LAB_CONTEXT -n clusterip-lab wait --for=condition=Ready pod/dns-client --timeout=120s
kubectl --context LAB_CONTEXT -n clusterip-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o yaml
```

Expected: two Ready backend Pods, one Ready client Pod, and a `CLUSTER-IP` on the Service. The actual IP is allocated by your cluster—**do not** copy an address from lesson diagrams into applications.

If Pods fail to become Ready:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab describe deployment echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get events --sort-by=.metadata.creationTimestamp
```

If the `web` container hits `Permission denied` on `/www`, check `fsGroup`, volume mounts, and `securityContext` on the actual Linux node; never fix it by making the container privileged.

### 8.5. Inspect DNS from the Client Pod

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web.clusterip-lab.svc
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- cat /etc/resolv.conf
```

Expected: the Service name resolves to the **ClusterIP**. In `resolv.conf`, you can see the namespace search domain, `svc` suffix, and cluster nameserver. Never assume all clusters share the same domain or DNS IP.

Compare the DNS-returned IP with the `CLUSTER-IP` column from:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o wide
```

If DNS errors out, check the Service, namespace, `dnsPolicy`, CoreDNS, and DNS egress NetworkPolicies; **never edit the selector to fix a DNS error** when the Service already exists.

### 8.6. Send Multiple Requests and Observe Backends

From the client Pod, call the Service name in the same namespace:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-web/
```

Example response:

```text
responded-by=echo-web-7c9b6f4f9d-xxxxx
```

The name above is illustrative only, not a fixed expected string. Repeat across new HTTP connections:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- sh -c 'for i in 1 2 3 4 5 6 7 8; do wget -q -T 3 -O - http://echo-web/; done'
```

You **may** see two different Pod names. However, if all 8 responses come from one backend, **do not conclude the Service is broken**: balancing algorithms, connection tracking, and timing can produce different distributions. Use EndpointSlices and readiness to confirm both Pods are in the backend set.

From a client in this namespace, the fuller name also works:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-web.clusterip-lab.svc/
```

### 8.7. Compare ClusterIP Against Pod IPs and EndpointSlices

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web -o yaml
```

EndpointSlices contain **Pod IPs**, port **8080**, `targetRef`, and `ready` conditions; the Service holds **ClusterIP** and port **80**. These are two separate layers, not copies of the same IP.

Try calling a backend directly: replace `WEB_POD_IP` with an **actual Pod IP** from the `IP` column:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://WEB_POD_IP:8080/
```

If this succeeds, you have verified the Pod IP and listener. Calling `http://echo-web/` next tests the **Service VIP** path. Never hardcode Pod IPs in long-lived apps; they can change on the next rollout.

### 8.8. Test Losing All Endpoints While the Service Remains

**This step intentionally disrupts the lab app**; never run it on a production Deployment. Inside the dedicated lab namespace, scale replicas to 0:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab scale deployment/echo-web --replicas=0
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -w
```

Wait until backend Pods disappear, then press `Ctrl+C` to stop watching. The Service still exists because we only scaled the **Deployment** without deleting the Service:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -T 3 -O - http://echo-web/
```

Expected: the Service retains its **ClusterIP**, and DNS still resolves the Service name; EndpointSlices **have no Ready backend endpoints** or have been removed. `wget` is expected to **exit non-zero** with connection refused, timeout, or another dataplane error. This is the intended experimental outcome: **VIP/DNS do not create backends when no serving Pods exist**.

Never draw conclusions from a single HTTP code or log line; verify Pod deletion timing, endpoint sets, and client behavior together.

Restore immediately after observing:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab scale deployment/echo-web --replicas=2
kubectl --context LAB_CONTEXT -n clusterip-lab rollout status deployment/echo-web --timeout=180s
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -q -T 3 -O - http://echo-web/
```

Expected: the application serves again through the **same Service name**, even though the scaled-up backend Pods have new names and IPs. If new Pods are not Ready, resolve image/scheduling/readiness causes before blaming ClusterIP.

### 8.9. Clean Up the Lab

Delete the `clusterip-lab` namespace only if **you created it for this lab and it holds no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace clusterip-lab
kubectl --context LAB_CONTEXT -n clusterip-lab get deployments,pods,services
kubectl --context LAB_CONTEXT delete namespace clusterip-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/clusterip-lab --timeout=120s
```

If using a shared namespace, delete only the **Deployment `echo-web`, Service `echo-web`, and Pod `dns-client`** created by this lab after verifying ownership; do not delete the namespace or other resources. This lab modifies no Nodes, CNI, kube-proxy, cluster DNS, or cluster-wide network policies.

## 9. Runbook: When Calling a ClusterIP from a Pod Fails

### 9.1. Diagnose from Outside In

**Step 1 — Pin down the exact client and target.** Which namespace is the client in, does it call `http://echo-web` or `http://echo-web.clusterip-lab`, which protocol TCP/UDP, and which port? Is it mistakenly calling `localhost` across Pods?

**Step 2 — Check DNS.** If the name does not resolve, check Service existence, search domains/`dnsPolicy`, CoreDNS, and NetworkPolicy. If it resolves, note the ClusterIP and continue.

**Step 3 — Check the Service spec.** Read `type`, `selector`, `ports[].port`, `targetPort`, and namespace. A right-named Service with a wrong `targetPort` still fails to serve.

**Step 4 — Check EndpointSlices.** Are there Ready endpoints? Does `targetRef` point to the right Pods? Does `kubernetes.io/service-name` match? A wrong selector or failing Pod readiness leaves no expected backends.

**Step 5 — Check Pods and application.** Are Pods Ready/Running? Check image pulls, logs, requests/limits, readiness probes, `0.0.0.0`/Pod IP binding, and actual listening ports. If `PodIP:targetPort` fails, do not blame ClusterIP yet.

**Step 6 — Check dataplane/policies/nodes.** If DNS, Service, EndpointSlices, and Pod IP all succeed yet ClusterIP fails, check ingress/egress NetworkPolicies, kube-proxy or CNI/eBPF dataplane, conntrack, routes, node health, and firewalls per authorized access.

**Step 7 — Verify recovery from the client.** Do not stop at Deployment `Available=True`; send actual requests from the client Pod and watch metrics, error rates, and latency.

### 9.2. Low-Impact Evidence-Gathering Commands

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n clusterip-lab get service echo-web -o yaml
kubectl --context LAB_CONTEXT -n clusterip-lab get pods -l app=echo-web -o wide
kubectl --context LAB_CONTEXT -n clusterip-lab get endpointslices -l kubernetes.io/service-name=echo-web -o yaml
kubectl --context LAB_CONTEXT -n clusterip-lab describe deployment echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n clusterip-lab logs deployment/echo-web -c web --tail=80
```

When testing DNS/HTTP from the actual client:

```bash
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- nslookup echo-web
kubectl --context LAB_CONTEXT -n clusterip-lab exec pod/dns-client -c client -- wget -T 3 -O - http://echo-web/
```

Read commands may require `get/list` on Services, Pods, EndpointSlices, Deployments, and `get pods/log`; `kubectl exec` requires appropriate `pods/exec` permissions. Never grant `cluster-admin` just to debug a Service. In production clusters, collecting logs/outputs must follow data-protection procedures.

### 9.3. Common Failure Table

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| `nslookup echo-web` reports NXDOMAIN | Wrong namespace/Service name, different search domain/DNS | `get svc`, `resolv.conf`, `nslookup echo-web.NAMESPACE.svc` |
| DNS returns IP yet `wget` fails to connect | No endpoints, wrong `targetPort`, policy/dataplane issue | EndpointSlice, Pod Ready, app listener |
| Service has `CLUSTER-IP` yet no backends | Wrong selector, unready Pods, or scaled to 0 | Compare `spec.selector` with Pod labels and conditions |
| Pod Running yet Service has empty Ready endpoints | Readiness probe failing, readiness gate, conditions unmet | `describe pod`, Events, `get endpointslices -o yaml` |
| Client calls `echo-web:8080` and fails; `echo-web` works | Confused Service `port: 80` with backend `targetPort: 8080` | `get svc -o yaml` and container config |
| `PodIP:8080` fails while `localhost` inside Pod works | Server binds only `127.0.0.1` | Startup command and server logs, test Pod IP |
| Pod IP works yet ClusterIP fails | Service VIP/dataplane, policy, selector/endpoint, or port | Service, EndpointSlice, and CNI/kube-proxy |
| Only Pods in other namespaces fail | Wrong short-name DNS, policy, or app authorization | Use `service.namespace.svc`, check NetworkPolicy |
| Only some requests fail during rollout | Old endpoints terminating, readiness/shutdown, keep-alive/conntrack | Pod Events, EndpointSlice conditions, client error rate |
| Repeated HTTP hits always reach one Pod | Keep-alive/conntrack/`sessionAffinity` or dataplane algorithm | Inspect EndpointSlices and connections; do not assume a bug |
| Calling ClusterIP from external laptop fails | Service is intentionally internal without external exposure | Use approved exposure method or debug `port-forward` |
| `kubectl port-forward` works yet Service fails | Port-forward bypasses Service/dataplane; backend may bind loopback | Test from another Pod via Pod IP and Service |
| `Forbidden` on `get endpointslices` or `exec` | Operator lacks RBAC | Check `auth can-i`; do not arbitrarily escalate permissions |

### 9.4. What Not to Do as a "Quick Fix"

- Never delete and recreate a Service before checking selectors, readiness, and EndpointSlices.
- Never hardcode Pod IPs or ClusterIPs across apps to bypass DNS.
- Never modify kube-proxy, iptables/nftables, eBPF, CNI, or CoreDNS on a production cluster to probe an unisolated issue.
- Never enable `hostNetwork: true`, `privileged`, or open a NodePort/LoadBalancer when the real issue is wrong bind address or `targetPort`.
- Never treat `sessionAffinity: ClientIP` as a replacement for a session store or user authentication.
- Never disable NetworkPolicy or Pod Security Admission cluster-wide just to make one Service "work."

## 10. Practical Operational Notes for Internal Services

### 10.1. Deployments and Serving Availability

A Service generally does not care whether backends come from a Deployment, StatefulSet, or standalone Pods, as long as the selector matches eligible Pods and ports work. Still, for APIs with continuous traffic, managing backends via a Deployment with **multiple replicas**, appropriate `RollingUpdate`, accurate readiness, and controlled shutdown minimizes disruption.

Even with `maxUnavailable: 0`, traffic loss can still happen from node failures, resource exhaustion, application bugs, policies, or network paths. A Service VIP does not replace end-to-end observability.

### 10.2. Updating Configuration via GitOps/Helm

Fields that should be reviewed together:

1. Do the Service name and namespace match client configuration?
2. Does the Service selector match the workload's `spec.template.metadata.labels`?
3. Does the named `targetPort` exist on the backend container?
4. Does readiness reflect **real** serving capability?
5. Do NetworkPolicies allow traffic from clients to backends and DNS egress?
6. Do resource requests/limits, topology/affinity, and replica counts provide adequate capacity?
7. Is there a migration plan when changing Service selectors, ports, or DNS names?

In GitOps/Helm environments, editing a Service with `kubectl edit` may be overwritten by the declarative source. Update **desired state** in the official repository and apply through change management.

### 10.3. Avoid Using Services as a Data Isolation Mechanism

A Service can be called by many in-cluster clients unless restricted by policy. Never rely on hard-to-guess DNS names, separate namespaces, or "internal" ClusterIPs to protect sensitive data.

Protection layers to consider:

- **NetworkPolicy** and CNI enforcement to define allowed sources, destinations, and ports.
- **mTLS/TLS and application authentication** to verify callers.
- **RBAC** for users/ServiceAccounts modifying Services, Pods, Secrets, and EndpointSlices; do not confuse API RBAC with permission to send network packets.
- **Pod Security** to restrict host networking, host mounts, and privileged containers in workloads.
- **Observability** tracking request/error rates, latency, connection failures, backend readiness, and rollout history.

### 10.4. IPv4, IPv6, and Static IPs

Clusters may support IPv4, IPv6, or dual-stack. Fields `ipFamilies`/`ipFamilyPolicy` and `clusterIPs` control allocation on compatible clusters. Never pick an arbitrary IP: a Service IP must lie within the cluster-permitted range and not collide with another Service.

Most apps should **let the cluster allocate ClusterIPs automatically** and rely on DNS. If a system genuinely requires a fixed IP, plan IP management and check immutability/allocation constraints rather than arbitrarily patching `clusterIP` on a running Service.

## 11. Self-Check Questions and Summary

1. **Why shouldn't apps call Deployment Pod IPs directly?** Because Pods can be replaced and change IPs on rollouts, rescheduling, or failures; Service names are stable.
2. **Is a ClusterIP a container running on a specific node?** No. It is a Service VIP implemented by the cluster's dataplane.
3. **Service has `port: 80`, `targetPort: 8080`. Which port do clients call on the Service name?** Port **80**; backends receive on port **8080**.
4. **What does `targetPort: http` mean?** It references the named port `http` declared on backend Pods instead of a fixed number.
5. **Service has `selector: app=api`, while Pods have `app=worker`. Will they be selected?** No. The selector must match Pod labels in the same namespace.
6. **DNS returns a ClusterIP, yet requests are refused. Can a Service exist with zero Ready Pods?** Yes; inspect EndpointSlices, readiness, and replicas.
7. **A client in namespace `checkout` calls Service `catalog` in `storefront`. Which name should it use?** For example, `catalog.storefront` or `catalog.storefront.svc` with standard cluster DNS.
8. **Does cluster DNS always use the suffix `cluster.local`?** No. That is a common default; clusters can configure other domains.
9. **Does `ClusterIP` automatically secure data between Pods?** No. NetworkPolicies, mTLS/TLS, authorization, and appropriate policies are required.
10. **Must 10 requests through a Service split 5–5 across two Pods?** No. Services operate at L4 and depend on connection tracking, affinity, and implementation algorithms.
11. **How does a ClusterIP Service differ from Headless?** ClusterIP provides a VIP; Headless sets `clusterIP: None` and uses DNS for direct endpoint discovery.
12. **Can you create a Service before backend Pods exist?** Yes. The Service exists with no serving endpoints until eligible Pods appear.
13. **When a Deployment scales to 0, is the ClusterIP deleted?** No, if the Service remains. It simply has no Ready backends.
14. **Should you open a NodePort just to fix a DNS name issue inside a namespace?** No. Diagnose DNS, selectors, EndpointSlices, and Pods first.
15. **Does a successful `kubectl port-forward` prove ClusterIP works?** No. The debug tunnel uses a different path from the Service dataplane.
16. **An app is running yet the Service is unreachable; what should you check first?** DNS/namespace, Service selector and `port`/`targetPort`, Pod readiness, EndpointSlices, bind address, and policies.

### Remember

- **ClusterIP is a Service's logical VIP**, stable over the Service's lifetime—neither a Pod IP nor a Node IP.
- **DNS lets clients use Service names** instead of storing backend addresses; the full form is `service.namespace.svc.<cluster-domain>`.
- **Service selector → Pod labels → EndpointSlice → Service dataplane** is the chain to inspect when connectivity fails.
- **`port` is for clients; `targetPort` is for backends.** Containers must actually listen on the right port and address.
- **Readiness governs normal backend eligibility**; a Service having a ClusterIP does not guarantee request success when no Ready endpoints exist.
- **ClusterIP normally balances at the connection/L4 level**, not guaranteeing even distribution per HTTP request.
- **ClusterIP neither exposes services to the Internet nor acts as a security boundary**; use NetworkPolicy and authentication per data sensitivity.
- **Always test from a client Pod, cross-check DNS/EndpointSlices/Pods**, and update desired state through standard operational workflows.

To keep internal Kubernetes services running reliably, think in three layers: **DNS name to locate the Service, ClusterIP to enter the data path, and EndpointSlice/Pod readiness to identify eligible serving backends**. When one layer misbehaves, diagnose that layer directly rather than deleting Services, opening public ports, or needlessly tampering with node networking.
