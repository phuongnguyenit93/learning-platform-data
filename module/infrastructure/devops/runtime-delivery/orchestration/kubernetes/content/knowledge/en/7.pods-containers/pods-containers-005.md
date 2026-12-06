# Distinguishing Declared `containerPort` From the Port Actually Listened On by the Application

> **Chapter: Pods and Containers.** This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: master how Kubernetes orchestrates Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling; practice deploying, updating, monitoring, and troubleshooting workloads according to **desired state** and safe operations. Here we focus on a common misconception that causes connectivity errors: **declaring a port in a manifest does not mean the application has opened that port**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `spec.containers[].ports[].containerPort` from the socket that the application process actually **binds/listens** on.
2. Explain the relationships among `containerPort`, `Service.spec.ports[].port`, `targetPort`, `nodePort`, and `hostPort`.
3. Determine when declaring `containerPort` is optional and when port names (`name`) affect Services, probes, and network policies.
4. Analyze why an application listening only on `127.0.0.1` works inside the Pod yet fails to receive requests sent to the **Pod IP**.
5. Read Deployment/Service manifests, inspect actual listening ports, and diagnose `connection refused`, timeouts, and cases where Pods are Ready yet the Service fails to serve traffic.

## 1. A Port Has Two Sides: Declared and Actual

In Kubernetes, a **Pod** is the unit of deployment, while a **container** holds the application process. The process itself decides where to open a socket, typically via code, environment variables, command-line arguments, or configuration files. For example, an HTTP server might make a call equivalent to `listen("0.0.0.0:8080")` and begin serving TCP/8080.

A manifest might describe that port as follows:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-example
spec:
  containers:
    - name: web
      image: nginx:1.27
      ports:
        - name: http
          containerPort: 80
          protocol: TCP
```

`containerPort: 80` states that **the container is expected to use TCP port 80**; it **does not instruct** Nginx to listen on port 80, does not open a firewall, and does not expose the port to the Internet. With the standard default configuration of the `nginx:1.27` image, Nginx listens on port 80 **because of Nginx's configuration**, not because `containerPort: 80` appears in the Pod.

If you change only `containerPort: 80` to `containerPort: 8080` while keeping the Nginx image/config unchanged, Nginx **does not automatically switch** to port 8080. Conversely, if you remove the `ports:` section from the Pod altogether while Nginx still listens on port 80, connections to **Pod IP:80** can still succeed when network paths and policies permit.

| Aspect | Declared `containerPort` | Actual Listening Socket |
|---|---|---|
| Where does it appear? | PodSpec: `spec.containers[].ports[].containerPort` (or Deployment's Pod template). | Inside the running process and Pod network namespace. |
| Who sets it? | The manifest author or deployment tool. | The application or server process based on runtime configuration. |
| Does it make the program open the port? | **No.** | **Yes**, once the process binds successfully and calls listen (for TCP). |
| Is it required to reach Pod IP by numeric port? | **No**, under standard networking. | **Yes**: there must be a matching listener and permitted network path. |
| Can it name a port? | **Yes**, via `name`, useful for Services, probes, and certain NetworkPolicies. | Kubernetes port names are not attributes of the OS socket. |
| Can they disagree? | Yes, and the API server may still accept the schema-valid manifest. | Port mismatches cause clients/probes targeting the wrong port to fail. |

**Core point:** `containerPort` is **declarative metadata in the PodSpec**, whereas an open port is the **actual runtime state of the process and network namespace**. Kubernetes does not verify at Pod creation time that the application is actually listening on `containerPort`.

## 2. What Actually Causes an Application to Listen on a Port?

At startup, the application reads configuration and creates sockets. Common configuration sources:

- **Startup flags:** e.g., `--port=8080` or `--listen=0.0.0.0:8080` if supported by the software.
- **Environment variables:** e.g., `PORT=8080`, **which only takes effect if the application is coded/configured to read that variable**.
- **Configuration files:** e.g., in Nginx, the `listen 80;` directive in the server config determines the port.
- **Application/image defaults:** software may default to listening on 80, 8080, 3000, or another port.

**Illustrative** example of an app coded to read `HTTP_PORT`:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api:1.0
    env:
      - name: HTTP_PORT
        value: "8080"
    ports:
      - name: http
        containerPort: 8080
```

This snippet is only a **configuration excerpt**; `registry.example.com/team/api:1.0` is an illustrative image name, not an image guaranteed to pull and run. `HTTP_PORT` is not a universal standard that Kubernetes forces every application to understand. If the app does not read that variable, `containerPort: 8080` will not fix the problem. For a real server, check its documentation and startup logs for the exact configuration syntax.

### 2.1 Bind Address: `127.0.0.1` vs. `0.0.0.0`

A socket is defined not only by **port number**, but also by **IP address** and **protocol**. For IPv4, distinguish:

| Application Listens On | Inside the Same Pod | Another Pod Accessing via Pod IP | Notes |
|---|---|---|---|
| `127.0.0.1:8080` | Usually reachable from another container **in the same Pod** via localhost. | **Cannot** reach this listener via Pod IP. | Binds only loopback in the Pod network namespace. |
| `0.0.0.0:8080` | Reachable via loopback and Pod IP unless blocked by network policy. | Reachable via Pod IP if routing and NetworkPolicy allow. | Binds all local IPv4 addresses. |
| `<Pod-IP>:8080` | Reachable via Pod IP. | Reachable via Pod IP if networking permits. | Depends on runtime-assigned IP; avoid hard-coding Pod IPs in apps. |
| `[::]:8080` | Depends on IPv6 configuration and socket options. | Depends on cluster IPv6/dual-stack setup and socket. | Do not assume equivalence to `0.0.0.0` in every environment. |

Containers normally **share the same Pod network namespace**, meaning they share the Pod IP and port set. Two containers in the **same Pod** cannot simultaneously bind the same address/protocol/port in a conflicting manner, regardless of whether their `containerPort` declarations match or differ. Two **separate Pods** have separate IP addresses and can both listen on port 8080 without conflict.

For instance, if a web app starts and listens only on `127.0.0.1:8080`, `curl http://127.0.0.1:8080` from inside the Pod succeeds, yet a Service pointing to `Pod IP:8080` cannot connect. Fix this in the **application's bind configuration**—such as binding `0.0.0.0` if permitted by policy—and restart/roll out per procedure. Changing `containerPort` alone will not change the bind address.

### 2.2 TCP and UDP Are Also Part of the Port

`protocol` in `containerPort` defaults to `TCP` if omitted; Kubernetes also supports other protocols depending on resource type/capabilities. A process listening on **UDP/5353** does not handle **TCP/5353** connections. Always verify both port number **and protocol** across the app, Pod, Service, and test tools.

## 3. Distinguishing Fields Containing the Word "port"

| Field / Concept | Location / Effect | Does It Make the App Listen Automatically? |
|---|---|---|
| `containerPort` | PodSpec; declares expected container port; can set `name`. | **No**. |
| `hostPort` | PodSpec; requests mapping a port on the **node** to a container port via CNI/runtime. | **No**; app must still listen at target. Adds node port/scheduling constraints. |
| `hostNetwork: true` | PodSpec uses the node's network namespace, so app ports can collide with or occupy node ports. | **No**; only changes the network space where the app runs. |
| `Service.spec.ports[].port` | Port clients call on the **Service address** (`ClusterIP`, etc.). | **No**. |
| `Service.spec.ports[].targetPort` | Target port on the **Pod** to which the Service forwards; can be a number or port name. | **No**; app must listen on that target port. |
| `Service.spec.ports[].nodePort` | Port on nodes allocated for `NodePort` or `LoadBalancer` Services with corresponding NodePort. | **No**; only creates an access/routing path at the Service layer. |
| `Ingress` / Gateway | Routing rules to backend Services (also depends on controller). | **No**; introduces extra network hops, TLS, host/path matching, and health checks. |
| `kubectl port-forward` | Temporary tunnel from the `kubectl` machine via API/kubelet to a Pod, or selecting a Pod via an object like a Service. | **No**; requires a real listener on the target port. |
| `EXPOSE` in Dockerfile | Metadata documenting which port an image intends to use. | **No**; nor does it publish ports in Kubernetes. |

In a Service, if `targetPort` is omitted, it typically defaults to `port`. Thus a Service exposing `port: 80` when the app listens only on 8080 will fail if you omit `targetPort` without noticing.

### 3.1 Path of a Request Through a Service

Suppose the application is actually listening on TCP/8080 on the Pod IP, while the Service exposes port 80:

```mermaid
flowchart LR
    C["In-cluster client"] -->|"TCP to Service:80"| S["Service web / ClusterIP:80"]
    S -->|"targetPort: 8080"| P["Pod IP:8080"]
    P --> A["App process LISTENING on TCP:8080"]
```

The `Service` provides a stable IP/DNS name and selects Pods by labels. Forwarding to the Pod may be implemented by kube-proxy or an alternative dataplane depending on the cluster. The **existence** of a Service does not prove Pods are listening on the right port or that endpoints are ready.

### 3.2 Named Ports and Numeric Ports

Kubernetes lets you assign a name to a container port:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

A Service can target by **number**:

```yaml
ports:
  - port: 80
    targetPort: 8080
    protocol: TCP
```

Or target by **name**:

```yaml
ports:
  - port: 80
    targetPort: http
    protocol: TCP
```

When `targetPort` is a **number**, Kubernetes uses that number directly; the Pod does not have to declare `containerPort`. When `targetPort` is a **name**, Kubernetes must resolve that name against the named ports declared on each matching Pod; the name `http` is never inferred from `Service.metadata.name` or container names. Named ports allow one Service to route to Pod versions using different internal port numbers, provided each Pod defines the matching name and the app actually listens on its port number.

**Classic trap:** A Pod declares `name: http, containerPort: 8080`, while Nginx actually listens only on 80. Service `targetPort: http` resolves to 8080 and fails. If you change the Service to numeric `targetPort: 80`, traffic may reach Nginx on 80 even though `containerPort` is still misdeclared; however, the metadata misleads operators and probes or policies using the port name can still fail. The sustainable fix is aligning **the port the app actually listens on, the named port declaration, `targetPort`, probes, and related configs**.

Some fields like `httpGet.port` in readiness/liveness probes accept **either a number or a port name**. If using a name, that name must be declared and resolvable on the Pod. Conversely, numeric HTTP probes do not require `containerPort` to be declared. Different probe types have their own rules; for instance, gRPC probes use numeric ports and require checking specific requirements before applying.

## 4. Example of a Consistent Working Deployment and Service

This example uses default Nginx, which typically listens on **TCP/80**. An existing lab namespace `ports-lab` is required; save the following into `web.yaml` and **deploy only to an environment you are authorized to modify**.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: ports-lab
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
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: ports-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Read the path accurately across all three layers:

1. **Application:** Default Nginx in this image is configured to listen on **TCP/80** inside the container; if using a customized image/config, verify via runtime observation.
2. **PodSpec:** `containerPort: 80` and `name: http` describe the container port; the readiness probe uses the name `http`, targeting port 80 on the Pod per probe mechanics.
3. **Service:** Clients call `web.ports-lab.svc:80`; the Service selects Pods with `app: web`, resolves `targetPort: http` to 80 via the Pod's named port, and forwards to Pod IP:80. NetworkPolicy, CNI, DNS, EndpointSlice readiness, and access controls can still affect this path.

**Namespace note:** The Service and the Pods it selects must reside in the same namespace. Declaring ports correctly will not fix a wrong `selector` or a Service and Pods placed in different namespaces.

## 5. Testing Two Intentional Port Errors to See the Impact

The snippets below are **illustrative variants**, not production manifests. Test only in a lab and restore the valid config afterward.

### 5.1 Declaring 8080 While the Application Still Listens on 80

Keep the Nginx image/config from the previous example, and modify only the Pod template:

```yaml
ports:
  - name: http
    containerPort: 8080  # Metadata changed only; default Nginx still listens on 80.
```

Keep Service `targetPort: http` and readiness probe `port: http`. Then:

- The API server still accepts the manifest as valid.
- The Service resolves `http` to **8080**, yet there is no listener on Pod IP:8080.
- The HTTP readiness probe also hits **8080** and repeatedly fails, so the Pod is not marked Ready; the Service may have no ready endpoints. Some clients also hit routing errors even while the Pod is `Running`.
- `kubectl get pods` can display `Running` alongside `READY 0/1`: **a running container process** is distinct from **being ready to serve requests**.

Restoring `containerPort: 80` (or actually configuring Nginx to listen on 8080 and updating the entire path and probes) brings all layers back into alignment.

### 5.2 Application Binding Only to Loopback

A custom application listening only on `127.0.0.1:8080` inside a Pod will answer `curl` from inside that container. However, kubelet HTTP probes by default target the **Pod IP**, not loopback inside the container; Services also forward to the Pod IP. Therefore, probes and Service requests normally cannot reach a loopback-only listener.

The solution is configuring the listener on an address reachable via the Pod IP—commonly `0.0.0.0:8080` for IPv4 Pods—while maintaining required network policies, RBAC, and authorization. Do not try to work around this using `hostPort`, `NodePort`, or exposing an ingress before confirming the app actually listens on the target address/port.

## 6. Inspecting and Troubleshooting Ports From Outside In

Investigation should follow the **request path**: client → DNS/Service → EndpointSlice/Pod IP → application listener. Use the right context and namespace, and observe actual errors before modifying configurations.

### Step 1 — Inspect Configurations Stored by Kubernetes (Read-Only)

```bash
kubectl config current-context
kubectl get deployment web -n ports-lab -o yaml
kubectl get service web -n ports-lab -o yaml
kubectl get pods -n ports-lab -l app=web -o wide
kubectl get endpointslices -n ports-lab -l kubernetes.io/service-name=web -o yaml
kubectl describe deployment web -n ports-lab
```

Cross-check `containerPort`, `name`, `protocol`, and Service `port`/`targetPort`; verify `metadata.labels` on the **Pod template** match Service `spec.selector`; check whether EndpointSlices contain Pod addresses and ready states. A Service lacking valid EndpointSlices/endpoints could be caused by selectors, readiness, namespaces, or controllers; do not immediately assume a port mismatch.

### Step 2 — Observe the Actual Listener (If Tools Exist in the Image)

Pick a specific Pod from `kubectl get pods ...`, then inspect logs and processes; replace `<pod-name>` with the real name:

```bash
kubectl logs -n ports-lab <pod-name> -c nginx
kubectl exec -n ports-lab <pod-name> -c nginx -- sh -c 'command -v ss && ss -lnt'
```

`ss` displays listening TCP sockets in the Pod's network namespace; the local address column distinguishes `127.0.0.1:80` from `0.0.0.0:80`. However, **many minimal images lack `ss`, `netstat`, a shell, or `curl`**; the command failing due to missing tools **does not prove** the app isn't listening. In that case use application logs, metrics, organization-approved debug tools, or an appropriate diagnostic container; only run commands in environments where you have permission and handle sensitive data carefully.

### Step 3 — Test the Service Path via port-forward

After deploying the lab example, in a **first terminal**:

```bash
kubectl port-forward -n ports-lab service/web 18080:80
```

And in a **second terminal** on the machine running `kubectl`:

```bash
curl --verbose --max-time 5 http://127.0.0.1:18080/
```

Here `18080` is a **local port on your machine**, and `80` is the **Service** port; `kubectl` selects a backend Pod to forward to the matching target port. To test a known Pod directly, you can use `kubectl port-forward -n ports-lab pod/<pod-name> 18080:80`. `port-forward` establishes a dedicated channel through the API/kubelet; **it does not fully test DNS, ClusterIP Service routing, NodePort, ingress, or NetworkPolicy as normal Pod-to-Pod traffic does**. A successful test only proves that the selected forwarding path and Pod listener respond.

### Step 4 — Test From Another Pod in the Cluster

If an **authorized** diagnostic Pod already exists in namespace `ports-lab`, send a request to `http://web.ports-lab.svc:80/` using that Pod's HTTP tool and observe the result. When testing from a diagnostic Pod in another namespace, the fully qualified name including namespace avoids hitting the wrong Service; results also depend on NetworkPolicy, DNS, Service proxy/dataplane, and endpoint states.

Do not spin up utility Pods or open network permissions in production solely for exercises. If the tool reports **HTTP 404/503**, distinguish HTTP responses returned by the app/ingress itself from TCP connection failures; an HTTP status code indicates at least one side processed an HTTP request.

### Step 5 — Check Readiness, Events, and Rollout Reality

```bash
kubectl rollout status deployment/web -n ports-lab --timeout=120s
kubectl describe pod -n ports-lab <pod-name>
kubectl get events -n ports-lab --sort-by=.metadata.creationTimestamp
```

`kubectl rollout status` waits for the Deployment to reach rollout completion per the controller, yet does not prove all traffic paths to the app are healthy. `kubectl describe pod` may report `Readiness probe failed: ... connect: connection refused`, pointing to a wrong port/bind address or an unready process. A `Ready` status can also mislead if probes hit a different port/path than real client traffic.

## 7. Distinguishing Symptoms to Troubleshoot at the Right Layer

| Symptom | Common Causes | Verification and Fix |
|---|---|---|
| `connection refused` when calling Pod IP:8080 | No listener on that IP:port, app not started, loopback-only bind, or dataplane reset. | Check logs, listeners, bind address; test the port configured in app; check EndpointSlice/proxy if via Service. |
| Connection timeout | NetworkPolicy, firewall, CNI, routing, unreachable endpoint, or hung app not replying. | Trace DNS → Service → EndpointSlice → Pod IP, policies, and logs/metrics; don't jump to blaming `containerPort`. |
| Pod `Running` yet `READY 0/1` | Probe wrong port/path/protocol, app still starting, or unresponsive. | Compare readiness/startup probes against listener/app health endpoint; check events. |
| Service has IP but no ready endpoints | Wrong selector, Pods in another namespace, Pods not Ready, or endpoint controller issue. | Compare Pod labels, `spec.selector`, namespace, and `EndpointSlice`. |
| `targetPort: http` fails | Pod lacks named port `http` or name resolves to a port with no listener. | Match `ports[].name` in Pod, `containerPort` number, and app logs/sockets; align them. |
| `targetPort: 8080` still works when Pod omits `containerPort` | Service uses numeric port; app actually listens on 8080 and network allows. | Valid behavior; consider adding declaration for documentation and named ports. |
| `localhost:8080` works inside container, fails from other Pods | App binds only `127.0.0.1` or network blocked. | Check listener's local address and test Pod IP; configure proper bind or fix policy. |
| `kubectl port-forward` succeeds yet Service access from other Pods fails | `port-forward` bypasses part of the Service/DNS/NetworkPolicy datapath. | Inspect DNS, Service, EndpointSlice, policies, and cluster dataplane directly. |
| `NodePort` allocated yet unreachable externally | No route to node, firewall/cloud security rules, Service lacks endpoints, or app wrong port. | Check node connectivity, policies, and NodePort → Service port → targetPort → listener mapping. |

### Readiness Probes Do Not Open Ports

`readinessProbe.httpGet.port: http` tells kubelet to **send probe requests** to the port named `http`; it does not start an HTTP server. `livenessProbe` detects containers needing a restart, while `startupProbe` delays liveness/readiness for slow-starting apps. Every probe must use the exact port and health endpoint path that the application actually serves. Misconfigured probes can make Kubernetes disrupt healthy application processes.

### Why "Opening a Port in YAML" Is Never Enough

For an application to receive requests, at minimum: the process must be running and listening on the matching **IP + port + protocol**; the Service (if used) must point to the right endpoints; the Pod must meet readiness conditions; and CNI/NetworkPolicy, DNS, network hops, and external access rules must permit traffic. `containerPort` only serves a declarative role between these layers.

## 8. Controlled Hands-On Exercise

**Scenario:** A team deploys a web frontend into namespace `ports-lab`. You need to prove Service port 80 reaches the right listener and understand the effects of misdeclared ports. Perform on an authorized lab cluster; commands using `create` or `apply` **modify cluster state**.

**Preparation:**

```bash
kubectl config current-context
kubectl get namespace ports-lab

# Run only if namespace does not exist and you are allowed to create it on the lab cluster:
kubectl create namespace ports-lab
```

Save `web.yaml` from Section 4. Once `ports-lab` exists, validate and deploy:

```bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml

# Commands below write to the lab cluster:
kubectl apply -f web.yaml
kubectl rollout status deployment/web -n ports-lab --timeout=120s
kubectl get service web -n ports-lab -o yaml
kubectl get endpointslices -n ports-lab -l kubernetes.io/service-name=web
```

**Observe and explain:**

1. Read `web.yaml` and identify **the port the app actually listens on**, `containerPort`, `Service.port`, `Service.targetPort`, and readiness probe. Why do all four places have `80` yet serve distinct roles?
2. Use `kubectl port-forward -n ports-lab service/web 18080:80` and `curl` locally to verify forwarding. Why does this result not prove another Pod can call the Service via DNS?
3. In a test copy of the manifest (never touching production), change only `containerPort: 80` to `containerPort: 8080`. Predict the effect on `targetPort: http` and the readiness probe, then verify with `kubectl describe pod`, EndpointSlice, and logs. Afterward, **restore 80**.
4. Suppose the Service is changed to numeric `targetPort: 80` while the Pod still has the wrong `containerPort: 8080`: will Service traffic necessarily fail? Which component can still fail because of the named port?
5. Suppose a custom app listens on `127.0.0.1:8080`. Explain why calls inside the Pod succeed while calls via Pod IP/Service fail, even if all port numbers are declared consistently.

**Answer hints:** (1) Listener is opened by Nginx; `containerPort` is metadata; `port` is the Service port; `targetPort` is the Pod target port, and the probe checks the listener. (2) Port-forward uses a separate tunnel, not replacing DNS/NetworkPolicy testing. (3) The name `http` resolves to 8080; probe fails and endpoints become Not Ready. (4) Numeric `targetPort` can reach listener 80 despite bad metadata; probes using the port name still target 8080. (5) Loopback accepts only intra-Pod traffic, not connections to the Pod IP.

## 9. Self-Check Questions

1. If `ports[].containerPort` is omitted from a Pod while the application still listens on TCP/8080, can another Pod connect to Pod IP:8080? Under what conditions?
2. Do `Service.port: 80`, `targetPort: 8080`, and `containerPort: 8080` automatically make the application listen on 8080?
3. When a Service uses `targetPort: http`, from which metadata is `http` resolved?
4. Two containers in the same Pod both attempt to bind `0.0.0.0:8080/TCP`. What happens?
5. Why does `curl localhost:8080` from a container inside the Pod not prove that the Service works?
6. Can `hostPort` or `NodePort` fix an application that binds only to `127.0.0.1`? Why should you not use them as a first resort?
7. Why are `Running`, `Ready`, and **actually serving clients on the right port** three distinct signals to verify separately?

**Short answers:** (1) Yes, if the app listens on Pod IP/`0.0.0.0` and networking/policies permit; declaring `containerPort` is not mandatory. (2) No, the app itself must bind/listen. (3) From the port name declared in `spec.containers[].ports[].name` on selected Pods. (4) Typically one process fails to bind because the address/protocol/port is already taken in the shared network namespace. (5) Loopback bypasses Pod IP, Service, and network policies. (6) No, they do not fix the listener binding and increase exposure/network constraints; fix the app's bind config instead. (7) A process can be running while unready, or probes may test a different path than actual client traffic uses.

## References

- [Kubernetes: Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod network sharing and container execution model.
- [Kubernetes: Services](https://kubernetes.io/docs/concepts/services-networking/service/) — distinguishing `port`, `targetPort`, named ports, and Service routing.
- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — how probes query endpoints and interpret results.
- [Kubernetes: Port Forward](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/) — port forwarding mechanics for testing applications.

## Conclusion

Always inspect **the actual port and address the application binds/listens on**, then align `containerPort`, named ports, `targetPort`, probes, and the Service path. `containerPort` documents and names ports in the PodSpec, but **does not open a socket, configure Nginx or the app, or publish a port**. When troubleshooting connectivity failures, verifying listener → Pod IP → readiness/EndpointSlice → Service/DNS/network in order helps pinpoint root causes and fix Kubernetes workloads safely.
