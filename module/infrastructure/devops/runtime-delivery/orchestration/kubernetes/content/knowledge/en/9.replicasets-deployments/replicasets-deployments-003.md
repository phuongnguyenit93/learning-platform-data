# Creating a Deployment with a Companion Service and Verifying Running Replicas

> **Chapter:** ReplicaSets and Deployments  
> **Context:** In Kubernetes, a Deployment declares the desired replica count and Pod version; a ReplicaSet maintains the Pod count from the template; a Service provides a stable access point to selected, ready Pods. You must verify **all three layers**: that the controller created enough Pods, that each Pod actually runs the application, and that the Service routes requests to the backends. This lesson walks from manifest to deployment, observation, fault injection, scaling, and troubleshooting in a test cluster.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **Deployment → ReplicaSet → Pod** relationship and why applications are typically managed by a Deployment rather than creating multiple Pods directly.
2. Write a Deployment manifest with `replicas`, `selector`, Pod template, resources, and readiness; and write a `ClusterIP` Service with matching selector/ports.
3. Understand that a Service selects **Pods by label**, not Deployments or ReplicaSets by name.
4. Verify **desired**, **created**, **ready**, and **available** replica counts, distinguishing them from container status.
5. Inspect EndpointSlices and test DNS, Service IP, and direct Pod IP connections; recognize the limitation of `port-forward` when attempting to demonstrate load balancing.
6. Scale replicas up/down and delete a Pod in a lab environment to observe self-healing.
7. Examine rolling updates, the impact of readiness, node resources, and `maxSurge`/`maxUnavailable` settings.
8. Isolate root causes when a Deployment has enough replicas yet the Service fails to serve, or when Service DNS resolves yet requests fail.

---

## 1. Why Are Deployment, ReplicaSet, and Service All Needed?

A single Pod can run containers, but **a Pod is an object with a finite lifecycle**: nodes can fail, Pods can be deleted, application versions need updates, and containers can become unable to serve. If you only create several Pods manually, you must track and recreate them yourself.

**Deployment** is the standard control layer for stateless applications requiring multiple replicas and sequential updates. It creates and manages ReplicaSets; each ReplicaSet manages its corresponding Pods.

**Service** solves a different problem: clients should not need to know in advance the IPs of running Pods. A Service has a relatively stable DNS name and ClusterIP over the Service's lifetime, and the Kubernetes dataplane routes traffic to eligible backends.

```mermaid
flowchart TD
    USER["In-cluster client"] --> DNS["DNS: replica-web.deployment-lab.svc"]
    DNS --> SVC["Service replica-web, ClusterIP:80"]
    SVC --> EP["EndpointSlice: backend Pods"]
    subgraph CTRL["Workload control"]
      DEP["Deployment replica-web, replicas=3"] --> RS["Deployment-managed ReplicaSet"]
      RS --> P1["Pod A: NGINX :80"]
      RS --> P2["Pod B: NGINX :80"]
      RS --> P3["Pod C: NGINX :80"]
    end
    EP --> P1
    EP --> P2
    EP --> P3
```

This diagram illustrates conceptual control relationships and the request path. **Packets do not pass through a ReplicaSet or Deployment**: those are state-management controllers/objects, not reverse proxies. When a request hits the Service, the dataplane (such as kube-proxy or an equivalent implementation) forwards traffic based on endpoint information and network policies.

### 1.1. Responsibility Matrix

| Component | Question answered | What is not automatically guaranteed |
| --- | --- | --- |
| Deployment | Which Pod template version and how many Pods are needed? | Application health, DNS, or request success |
| ReplicaSet | Do Pods matching the template/selector meet desired replicas? | Image pull success, Pod Ready, or traffic distribution |
| Pod | Which node runs one or more containers and what is their status? | Being discoverable by clients via a stable name |
| Service | Which entry point do clients call and which Pods are backends? | Having Ready backends if selector or app is wrong |
| EndpointSlice | Which backend addresses/ports and endpoint conditions are published? | That routes, CNI, or the target app actually work |
| Scheduler | Which eligible node with sufficient resources gets the Pod? | That containers run cleanly after placement |
| Kubelet/runtime | Starts containers, runs health checks, reports status | That business logic returns correct results |
| DNS and dataplane | Resolves Service names and forwards packets to endpoints | That ReplicaSet created enough Pods or API SLOs are met |

### 1.2. Why Not Create a Service and Expect It to Create Pods?

A Service **does not create workloads**. If a Service has `selector: {app: replica-web}` while no eligible Pods carry matching labels, the Service may still receive a ClusterIP, but it will have no ready endpoints to forward to.

Conversely, if a Deployment has three `Ready` Pods **without a Service**, the app can still respond on Pod IPs, but clients must discover Pods themselves and handle IP changes. The two resource groups complement each other.

### 1.3. The Desired State Model

Suppose a Deployment declares:

```yaml
spec:
  replicas: 3
```

If only two matching Pods exist because one was deleted, the ReplicaSet controller detects the discrepancy and attempts to create a replacement Pod. If all three Pods exist but one is not `Ready`, the ReplicaSet does not understand application bugs or create a fourth Pod just to get three Ready Pods; kubelet, probes, and Deployment conditions reflect this state.

**Having the right Pod count is not equivalent to having enough serving capacity.** That is a key point to verify hands-on.

---

## 2. Understanding Selectors and Labels Before Creating Resources

### 2.1. Deployment Selector and Pod Template Labels

A Deployment uses `spec.selector` to identify Pods/ReplicaSets within its management scope, following controller matching and ownership rules. A simple configuration:

```yaml
spec:
  selector:
    matchLabels:
      app: replica-web
  template:
    metadata:
      labels:
        app: replica-web
        tier: frontend
```

`selector.matchLabels` must match the Pod template labels. If the manifest breaks this relationship, the API may reject the Deployment. For an `apps/v1` Deployment, `spec.selector` is required and generally **cannot be modified after creation**.

**Avoid overly broad selectors** when multiple controllers create Pods in the same namespace. For example, using only `app: web` across two unrelated Deployments can cause overlap. Use deliberate labels aligned with ownership and release management.

### 2.2. Service Selector Matches Pod Labels

An independent Service has:

```yaml
spec:
  selector:
    app: replica-web
  ports:
    - port: 80
      targetPort: http
```

The Service uses its selector to find **Pods with label `app: replica-web`** in its namespace—not by Deployment name.

Three scenarios:

| Service configuration | Typical result |
| --- | --- |
| Selector matches Ready Pods | EndpointSlice reflects matching backends |
| Wrong selector, no Pods match | Service exists but has no matching backends |
| Selector matches unready Pods | Endpoints may be marked unready; normal routing excludes unready backends |

EndpointSlices can reflect both unready and terminating endpoints depending on conditions; therefore, inspect **addresses and conditions**, not merely the count of EndpointSlice objects.

### 2.3. `port`, `targetPort`, and `containerPort` Are Not the Same Thing

| Field | Location | Role |
| --- | --- | --- |
| `containers[].ports[].containerPort` | Pod template | Documents the port the container is expected to use; can be named |
| `Service.spec.ports[].port` | Service | Port clients use to call the Service |
| `Service.spec.ports[].targetPort` | Service | Destination port on the Pod; can be a number or declared port name |
| `Service.spec.ports[].name` | Service | Service port name; useful for multi-port Services or integrations |

Example:

```yaml
# In container
ports:
  - name: http
    containerPort: 80

# In Service
ports:
  - name: http
    port: 80
    targetPort: http
```

When a client calls `http://replica-web:80`, the Service/dataplane forwards to the container port named `http`, which is 80 here. **Declaring `containerPort` does not open a socket**: the application inside the container must still actually listen on that port.

### 2.4. Distinguishing Names and Scope

In this lab, the namespace is `deployment-lab`; the Deployment, Service, and Pods belong to this namespace.

Common DNS names:

```text
replica-web
replica-web.deployment-lab
replica-web.deployment-lab.svc
replica-web.deployment-lab.svc.cluster.local
```

The short name `replica-web` typically resolves inside Pods in the **same namespace** via DNS search paths. `cluster.local` is a common default cluster domain, though **it can be customized**. Do not hardcode DNS domains without verifying your environment.

---

## 3. Preparing a Safe Practice Environment

> The following operations create and delete resources. Use only a lab cluster where you have appropriate permissions. Do not apply to shared/production namespaces; public `LoadBalancer` Services or persistent volumes are not needed for this lesson.

### 3.1. Check kubeconfig and context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

`kubectl` sends requests to the active **context** in kubeconfig, which references a cluster, user, and default namespace. Using valid YAML against the wrong context can create a Deployment on an unintended cluster.

### 3.2. Check required permissions

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n deployment-lab
kubectl auth can-i create services -n deployment-lab
kubectl auth can-i get pods -n deployment-lab
kubectl auth can-i get endpointslices.discovery.k8s.io -n deployment-lab
```

If the namespace does not exist yet, `can-i` still checks authorization for that namespace name without creating it. It does not prove admission, quotas, image pulls, or Pod execution will succeed.

### 3.3. Create a dedicated namespace

```bash
kubectl create namespace deployment-lab
kubectl get namespace deployment-lab
```

If the namespace already exists, `create` may return `AlreadyExists`; **do not delete** it unless you are certain it belongs solely to you. In environments without Namespace creation permissions, ask an administrator for a dedicated lab namespace and substitute its name throughout all examples.

Separating namespace creation allows server-side checks and Deployment/Service operations to run against an already-existing namespace.

### 3.4. Technical Assumptions for This Exercise

- The cluster has nodes with enough resources to run **three NGINX Pods** and one debug client Pod.
- The cluster can reach the image registry, or images are cached on nodes.
- CNI, Service dataplane, and cluster DNS are configured.
- No NetworkPolicy or admission policy blocks the flows used in this exercise, or necessary exceptions are granted.
- The namespace has quotas and security policies permitting the example manifest.

If the environment lacks any prerequisite, use Events and specific messages to adjust **within cluster policies** rather than bypassing security controls.

---

## 4. Writing a Runnable Deployment and Service Manifest

The lab goal is to run **three NGINX replicas**, where each replica returns **its own Pod name** over HTTP. That way, calling the Service shows more than an identical default page—it helps you observe which backend handled the request.

Save as `replica-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: replica-web
  namespace: deployment-lab
  labels:
    app: replica-web
    part-of: deployment-training
spec:
  replicas: 3
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: replica-web
  template:
    metadata:
      labels:
        app: replica-web
        tier: frontend
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command:
            - /bin/sh
            - -c
          args:
            - |
              printf 'served-by=%s\n' "$HOSTNAME" > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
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
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: replica-web
  namespace: deployment-lab
  labels:
    app: replica-web
    part-of: deployment-training
spec:
  type: ClusterIP
  selector:
    app: replica-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

### 4.1. Why Does the Example Have NGINX Write Its Own Pod Name?

Inside a container, `$HOSTNAME` is normally set by Kubernetes to the Pod's hostname unless configured otherwise. The shell writes:

```text
served-by=replica-web-<replicaset-hash>-<pod-suffix>
```

into `index.html`, then uses `exec` to run NGINX as the main process. Each Pod produces its own name. When clients receive output from different Pod names, you gain additional evidence that multiple backends are serving.

**Limitation:** This example writes directly to the image filesystem and runs NGINX on port 80 using the image's default setup. This is a lab exercise, **not** a hardened production manifest. For production, use non-root images, read-only root filesystems, appropriate writable volumes, digest-pinned images, and `securityContext` aligned with cluster policies.

`nginx:stable-alpine` is a **tag that can change over time**; production should use verified digests/versions. If this image is disallowed by admission policies or unavailable in your registry, substitute an organization-approved image that provides a stable HTTP endpoint.

### 4.2. Reading Key Fields

| Field | Meaning |
| --- | --- |
| `replicas: 3` | ReplicaSet is requested to maintain three Pods matching the template |
| `selector.matchLabels` | Label set that must match the Pod template |
| `template.metadata.labels` | Actual labels on new Pods, used by controllers and Services |
| `template.spec.containers` | Containers created in **each** Pod |
| `resources.requests` | Used by the scheduler for placement decisions; each replica requires these resources |
| `resources.limits` | Runtime container ceiling enforced by the system |
| `readinessProbe` | Signals the container is eligible to serve; affects Pod readiness and endpoints |
| `livenessProbe` | Tells kubelet when to restart an unhealthy container |
| `strategy.maxSurge: 1` | Allows temporarily creating up to one extra Pod during rolling updates per calculation rules |
| `strategy.maxUnavailable: 0` | During rolling updates, targets not proactively reducing available replicas below desired |
| Service `type: ClusterIP` | Provides an internal cluster Service IP |
| Service `selector` | Finds Pods carrying `app: replica-web` |
| Service `targetPort: http` | Forwards to the Pod port named `http` |

`maxSurge` and `maxUnavailable` apply when modifying the **Pod template** during a rollout, not when merely scaling `replicas`. Even with `maxUnavailable: 0`, disruptions can still occur from node failures, unhealthy apps, capacity shortages, or network outages.

### 4.3. Why Include a Readiness Probe?

A Pod may be created with its container running while NGINX has not opened its port yet, is still preparing config, or has a failing HTTP handler. Readiness prevents Kubernetes from treating the Pod as a normal backend too early.

In this example, `GET /` succeeds once NGINX serves the generated file. In real apps, the readiness endpoint should reflect **meaningful request-handling capability** rather than unconditionally returning 200.

Do not use liveness as a substitute for readiness: prolonged liveness failures restart containers. If an external dependency like a database is temporarily unhealthy while the app can retry and recover, failing readiness is usually far better than constant restarts.

### 4.4. Why Do Service and Deployment Share the Same Name?

Both have `metadata.name: replica-web`, yet they are **different resource kinds**:

```text
Deployment: apps/v1, deployments, deployment-lab/replica-web
Service:    v1,      services,    deployment-lab/replica-web
```

There is no automatic rule that "a Service with the same name picks that Deployment." Backend selection comes solely from **Pod labels and the Service selector**.

---

## 5. Validating the Manifest and Creating Resources

### 5.1. Client-side check

```bash
kubectl apply --dry-run=client -f replica-web.yaml
```

Client dry-run catches basic input errors, but **does not** prove RBAC, admission, quotas, CNI, scheduling, or image pulls will succeed.

### 5.2. API server check if appropriate

Since the `deployment-lab` namespace was created in Section 3:

```bash
kubectl apply --dry-run=server -f replica-web.yaml
```

Server dry-run validates schema, authorization, and admission on the API server without persisting changes. It does not launch real containers. Admission webhooks that do not support dry-run may affect the check; read server messages rather than disabling validation indiscriminately.

### 5.3. Apply the declarative configuration

```bash
kubectl apply -f replica-web.yaml
```

Typical output:

```text
deployment.apps/replica-web created
service/replica-web created
```

Reapplying when neither the manifest nor managed state changed typically outputs `unchanged`. Responses like `created`, `configured`, or `unchanged` only report API acceptance; **they do not guarantee three Ready Pods**.

### 5.4. Inspect the created object chain

```bash
kubectl -n deployment-lab get deployment replica-web -o wide
kubectl -n deployment-lab get replicasets -l app=replica-web -o wide
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab get service replica-web -o wide
```

You will see:

1. One Deployment named `replica-web`.
2. At least one ReplicaSet created by the Deployment; its name normally includes a Pod template hash.
3. Three Pods managed by the ReplicaSet once converged.
4. One Service with a ClusterIP and port 80.

ReplicaSet and Pod names are dynamically generated; never hardcode them in automation scripts. Selectors and owner references are far more reliable than guessing names.

---

## 6. Properly Verifying Replica Counts

A healthy Deployment requires checking **desired**, **existing**, **ready**, and **available** counts.

### 6.1. Inspect the Deployment

```bash
kubectl -n deployment-lab get deployment replica-web
kubectl -n deployment-lab describe deployment replica-web
kubectl -n deployment-lab rollout status deployment/replica-web --timeout=180s
```

Illustrative output example:

```text
NAME          READY   UP-TO-DATE   AVAILABLE   AGE
replica-web   3/3     3            3           2m
```

| Column | Practical meaning |
| --- | --- |
| `READY 3/3` | Ready Pods compared to desired count observed by Deployment |
| `UP-TO-DATE 3` | Pods matching the latest template per Deployment |
| `AVAILABLE 3` | Pods meeting Deployment availability criteria |
| `AGE` | Age of the Deployment object |

When **only 2/3 are Ready**, never report "all three replicas are operational" even though `replicas: 3` is in the manifest and three Pod objects exist. Inspect which Pod is not Ready and why.

`kubectl rollout status` monitors Deployment rollout convergence; it does not test full application behavior or public Internet reachability.

### 6.2. Inspect status fields directly

```bash
kubectl -n deployment-lab get deployment replica-web -o yaml
```

Fields to inspect:

```yaml
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 3
  availableReplicas: 3
  updatedReplicas: 3
  observedGeneration: 1
```

This is an **illustrative snippet**; status fields appear as the controller observes state and may not all be populated immediately upon creation.

- `spec.replicas`: count declared by the operator.
- `status.replicas`: Pods observed by the controller as within scope.
- `status.readyReplicas`: Pods passing readiness.
- `status.availableReplicas`: Pods counted available per Deployment rules, including `minReadySeconds` if configured.
- `status.updatedReplicas`: Pods running the current Pod template.
- `metadata.generation` and `status.observedGeneration`: indicate which desired spec generation the controller has observed.

**Observation is not a synchronous transaction.** The API accepts a Deployment before the scheduler/kubelet creates Pods and updates status. Brief discrepancies right after `apply` are normal; persistent discrepancies warrant checking Events.

### 6.3. Inspect the ReplicaSet

```bash
kubectl -n deployment-lab get replicasets -l app=replica-web
kubectl -n deployment-lab describe deployment replica-web
```

Example:

```text
NAME                     DESIRED   CURRENT   READY   AGE
replica-web-6f8c7c9d5f  3         3         3       2m
```

A new ReplicaSet is typically created when the Pod template changes; during rolling updates, **multiple ReplicaSets can coexist**, and old ReplicaSets may be scaled to 0 to retain revision history. Therefore, do not require "only one ReplicaSet exists" as a Deployment health criterion.

### 6.4. Inspect each Pod

```bash
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab get pods -l app=replica-web --show-labels
kubectl -n deployment-lab wait \
  --for=condition=Ready pod -l app=replica-web --timeout=180s
```

Illustrative output:

```text
NAME                           READY   STATUS    RESTARTS   IP
replica-web-6f8c7c9d5f-a1111   1/1     Running   0          10.0.1.8
replica-web-6f8c7c9d5f-b2222   1/1     Running   0          10.0.2.9
replica-web-6f8c7c9d5f-c3333   1/1     Running   0          10.0.1.11
```

The names and IPs above are **examples only**, not reusable addresses.

- `READY 1/1` means the single container in this example is Ready.
- `Running` is a high-level phase/display state, **not equivalent** to all containers being Ready.
- `RESTARTS` reflects recorded container restarts; after restarting, a Pod can still become Ready.
- `IP` is the Pod IP, which can change if the Pod is recreated.
- `NODE` (shown with `-o wide`) verifies which machine each Pod was scheduled onto.

**Three Ready Pods might reside on the same node.** Never infer that three replicas survive losing three nodes or automatically span three availability zones.

### 6.5. Ownership path

A Pod created by a ReplicaSet typically has an owner reference pointing to that ReplicaSet; the ReplicaSet has an owner reference pointing to the Deployment.

```mermaid
flowchart TD
    D["Deployment replica-web"] -->|"owner: Deployment"| RS["ReplicaSet replica-web-<hash>"]
    RS -->|"owner: ReplicaSet"| A["Pod A"]
    RS --> B["Pod B"]
    RS --> C["Pod C"]
    S["Service replica-web"] -. "selector app=replica-web" .-> A
    S -. "selector app=replica-web" .-> B
    S -. "selector app=replica-web" .-> C
```

Inspect a specific Pod after retrieving its actual name:

```bash
kubectl -n deployment-lab get pods -l app=replica-web

kubectl -n deployment-lab get pod TEN_POD_THUC_TE \
  -o jsonpath='{.metadata.ownerReferences[0].kind}{" "}{.metadata.ownerReferences[0].name}{"\n"}'
```

Output is normally `ReplicaSet TEN_REPLICASET`. Do not directly edit a Deployment-owned ReplicaSet for persistent image/replica changes: the Deployment continues reconciling against its Pod template and desired replica count.

---

## 7. Verifying the Service Has Real Backends

### 7.1. Inspect ClusterIP and selector

```bash
kubectl -n deployment-lab get service replica-web -o wide
kubectl -n deployment-lab describe service replica-web
kubectl -n deployment-lab get service replica-web -o yaml
```

Information to verify:

- `type: ClusterIP`.
- `clusterIP` is assigned (except special ClusterIP-less configurations).
- `ports[].port` is 80/TCP.
- `ports[].targetPort` is `http`, matching the named port in the Pod template.
- `selector.app` is `replica-web`.

The ClusterIP is assigned by Kubernetes to the Service, **not** one of the three Pod IPs. Clients typically connect via DNS name rather than hardcoding the ClusterIP.

### 7.2. Inspect EndpointSlices

In modern Kubernetes versions, EndpointSlices are the primary source describing a Service's backends.

```bash
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web

kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
```

Illustrative excerpt:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  labels:
    kubernetes.io/service-name: replica-web
addressType: IPv4
ports:
  - name: http
    port: 80
    protocol: TCP
endpoints:
  - addresses: ["10.0.1.8"]
    conditions:
      ready: true
  - addresses: ["10.0.2.9"]
    conditions:
      ready: true
```

On real clusters, addresses, EndpointSlice count, and conditions vary. Three backend Pods do not have to sit in a **single** EndpointSlice; the controller can split them when needed.

When reading EndpointSlices:

1. Count **endpoints** and cross-check addresses against Pod IPs—do not just count EndpointSlice objects.
2. Check `conditions.ready`, along with `serving`/`terminating` when present.
3. Check the actual ports and port names.
4. Cross-check Pod labels and readiness if backends are missing.
5. Remember EndpointSlices update asynchronously right after Pod state transitions.

### 7.3. Why Are EndpointSlices More Important Than Just `get all`?

The command:

```bash
kubectl -n deployment-lab get all
```

does not display every Kubernetes resource, nor does it replace inspecting EndpointSlices, policies, or volumes. If a Service does not respond, **reading only Deployment and Pods** misses the link between selector, readiness, and published backends.

### 7.4. A Service Does Not Promise Every Request Hits a Different Pod

Backend selection depends on the dataplane, connection tracking, session affinity, traffic policies, and how clients open connections. Kubernetes does not guarantee **strict round-robin per request across Pods**.

For example, an HTTP client reusing a persistent connection may keep hitting the same backend across many requests. Ten sequential HTTP requests might coincidentally touch only two of three Pods even when all three are healthy.

Therefore, combine multiple checks:

- **Count Ready Pods** at the Deployment/Pod layer.
- **Count backends** and inspect conditions via EndpointSlices.
- **Test each Pod IP directly** to prove every replica can serve.
- **Test via the Service** to prove the DNS/ClusterIP/dataplane path works.

Never rely on a single form of evidence.

---

## 8. Hands-On HTTP Verification for Each Replica

### 8.1. Create a client Pod in the same namespace

To test **real traffic over the Pod/Service network** from inside the cluster, create a BusyBox Pod:

```bash
kubectl -n deployment-lab run http-client \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n deployment-lab wait \
  --for=condition=Ready pod/http-client --timeout=90s
```

If the debug Pod fails to become Ready, inspect image pull, scheduler, admission, and runtime; do not conclude the Service is broken just because the client failed to start.

### 8.2. Test Service DNS

```bash
kubectl -n deployment-lab exec http-client -- cat /etc/resolv.conf
kubectl -n deployment-lab exec http-client -- nslookup replica-web
kubectl -n deployment-lab exec http-client -- nslookup replica-web.deployment-lab.svc
```

Successful name resolution proves **DNS discovery** returns an appropriate address. It **does not yet** prove TCP/HTTP connectivity to backends works.

If your cluster uses a domain other than `cluster.local`, use the search suffix observed in `/etc/resolv.conf`.

### 8.3. Call the Service via its stable name

```bash
kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://replica-web/
```

Expected response format:

```text
served-by=replica-web-6f8c7c9d5f-a1111
```

Run multiple **separate HTTP connections** from the client:

```bash
kubectl -n deployment-lab exec http-client -- sh -c \
  'for n in 1 2 3 4 5 6 7 8 9 10 11 12; do wget -qO- http://replica-web/; done'
```

If you observe multiple `served-by` values, you have observed requests reaching multiple replicas. If you see only **one** value, **that alone is insufficient to conclude** the Service is broken or failing to load balance: backend selection has no strict fairness guarantee over 12 requests, and behavior depends on the dataplane and connections.

### 8.4. Prove each Pod serves individually

List actual Pod IPs:

```bash
kubectl -n deployment-lab get pods -l app=replica-web -o wide
```

From `http-client`, call **each observed Pod IP** directly:

```bash
# Replace DIA_CHI_POD_1 with the actual Pod IP; repeat for Pods 2 and 3
kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://DIA_CHI_POD_1/

kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://DIA_CHI_POD_2/

kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://DIA_CHI_POD_3/
```

Each call should return `served-by=...` matching **that specific Pod's name** if the container works properly. Combined with EndpointSlices showing `ready: true`, this provides strong evidence that **all three replicas are functioning**.

Keep in mind:

- Pod IPs change when Pods are replaced, so never put Pod IPs into long-lived client configs.
- NetworkPolicies or network infrastructure may restrict direct Pod IP calls; analyze direct-path failures against policy.
- Calling Pod IPs directly **bypasses the Service**; you must still test through the Service to verify the dataplane.

### 8.5. Why Does `kubectl port-forward service/...` Not Prove Load Balancing?

You can try:

```bash
kubectl -n deployment-lab port-forward \
  service/replica-web 8080:80
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8080/
```

`kubectl port-forward service/replica-web` picks a single matching Pod to establish a port-forwarding session through the Kubernetes API. It **does not simulate normal request flows entering ClusterIP with backend selection**.

Repeated `curl` calls over the **same port-forward session** will typically hit the same Pod—this is completely normal. Use `http-client` inside the cluster to test the Service path and EndpointSlices to verify all backends. Stop port-forwarding with `Ctrl+C`.

### 8.6. Initial Verification Checklist

| Check | Expected evidence | Meaning |
| --- | --- | --- |
| Deployment | `READY 3/3`, `AVAILABLE 3` | Controller has enough available Pods per conditions |
| ReplicaSet | `DESIRED 3`, `CURRENT 3`, `READY 3` | ReplicaSet manages three matching Pods |
| Pods | Three Pods with `READY 1/1` | Containers in all three Pods pass readiness |
| Pod IPs | Three IPs belonging to the three running Pods | Pod network connectivity allocated |
| Service | Has ClusterIP, selector `app=replica-web` | Service declared and allocated an address |
| EndpointSlices | Matching backends present with ready conditions | Service found the backend Pods |
| Call each Pod IP | Each Pod returns its own name | Each replica serves HTTP directly |
| Call `http://replica-web` | HTTP returns content from a backend | DNS + dataplane + backend work along test path |

**Do not label a Deployment "HA" solely because it passes this checklist**: fault tolerance also depends on node/zone distribution, control plane availability, networking, data persistence, actual load, and dependencies.

---

## 9. When a Pod Is Deleted, What Does the ReplicaSet Do?

The ReplicaSet's purpose is to maintain the desired Pod count. In the lab, we can observe this by deleting one **specific** Pod without modifying the Deployment.

### 9.1. Find a Pod in the right namespace

```bash
kubectl -n deployment-lab get pods -l app=replica-web
```

Note an actual Pod name, e.g., `replica-web-<hash>-<suffix>`.

### 9.2. Delete one Pod on the lab cluster

```bash
kubectl -n deployment-lab delete pod TEN_POD_CAN_THU
kubectl -n deployment-lab get pods -l app=replica-web -w
```

**Do not** type `TEN_POD_CAN_THU` literally; substitute the real Pod name you picked. Never run this test in production without change approval.

Expected observations:

1. The selected Pod transitions to terminating.
2. The ReplicaSet detects active matching Pods fell below desired and creates a replacement Pod.
3. The scheduler places the new Pod on an eligible node.
4. Kubelet starts the container and runs readiness checks.
5. The Deployment returns to target Ready/Available replicas once all conditions pass.
6. EndpointSlice updates backends: old Pod IP is removed or marked appropriately, and the new Pod IP appears when ready.

Pod count may temporarily differ from desired due to asynchronous termination and replacement. **Do not** conclude failure merely from a brief `2/3 READY` window.

### 9.3. Why Does Deployment Self-Heal Pod Count Yet Fail to Fix App Bugs?

If an image is broken or liveness continually fails, the ReplicaSet still tries to maintain the Pod count. However, new Pods will continue crashing or failing readiness.

Self-healing at the **Pod existence** layer does not mean self-healing **application logic**. For systemic issues like missing images, bad configs, or database outages, continuously recreating Pods will not resolve the root cause.

---

## 10. Scaling a Deployment and Verifying Replica Changes

### 10.1. Prefer editing the manifest under declarative management

To scale from three to five replicas, update `replicas` in `replica-web.yaml`:

```diff
 spec:
-  replicas: 3
+  replicas: 5
```

This is an **illustrative diff**, not standalone YAML. Next:

```bash
kubectl diff -f replica-web.yaml
kubectl apply -f replica-web.yaml

kubectl -n deployment-lab rollout status \
  deployment/replica-web --timeout=180s

kubectl -n deployment-lab get deployment replica-web
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
```

Expected if capacity suffices: five Pods become Ready; EndpointSlice reflects the new backends. The Service **does not need to change its name or ClusterIP** when Pod count increases.

### 10.2. Direct `kubectl scale` command

In a lab or controlled incident response, you can also run:

```bash
kubectl -n deployment-lab scale \
  deployment/replica-web --replicas=4
```

This sets the replica count on the live object via the API. It **does not automatically edit the source file**. If the file still lists five replicas, **configuration drift** now exists between Git/manifests and the cluster.

What happens on the next `kubectl apply` depends on apply mode, field ownership, and other controllers. For production workloads, establish a single source of truth for replicas: manifest, HPA, or GitOps tool.

### 10.3. HPA Scales Pods, Not Individual Containers

If an HPA is configured with suitable metrics, it can automatically adjust the Deployment's replica count. Kubelet and the scheduler still must start new Pods; requests, quotas, and node capacity can constrain how fast backends spin up.

Avoid having a pipeline hardcode `.spec.replicas` while an HPA continuously updates the same field without clear ownership policies. **Increasing desired replicas does not guarantee actual capacity increased**; inspect Ready Pods and request/latency metrics.

### 10.4. What Is the Impact of Scaling Down?

Reducing replicas—for example from five back to three—causes the controller to select Pods to terminate per its selection rules. Do not rely on predicting exactly which Pod gets deleted. When a Pod terminates:

- Service/EndpointSlices update backend status accordingly.
- The app must handle graceful shutdown and finish in-flight requests.
- For long-lived connections or WebSockets, clients need retry/reconnect logic.
- Old Pod IPs cease to be valid endpoints.

Do not treat scaling down as harmless if the app holds in-memory sessions, active queue consumers, or unpersisted local data.

---

## 11. Rolling Update: Old and New Replicas Coexisting

### 11.1. Modifying the Pod Template Creates a New Revision

When you change a field in `spec.template`—such as image, command, env, or Pod template annotations—the Deployment controller can create a new ReplicaSet to execute a rollout.

```mermaid
sequenceDiagram
    participant OP as Operator
    participant API as API server
    participant DEP as Deployment controller
    participant OLD as Old ReplicaSet
    participant NEW as New ReplicaSet
    participant EP as Service / EndpointSlice
    OP->>API: apply new Pod template
    API-->>DEP: new Deployment generation
    DEP->>NEW: Create/scale up replicas per strategy
    NEW-->>EP: New Pods become Ready
    DEP->>OLD: Scale down old replicas when permitted
    OLD-->>EP: Old Pods stop serving / terminate
    DEP-->>API: Update rollout status
```

This is a logical model; controller actions do not necessarily occur in strict lockstep along each arrow. The Service selects matching Pods **by selector and readiness**, regardless of whether they belong to the old or new ReplicaSet.

### 11.2. Controlled Rollout Exercise

You can use a restart to trigger a new Pod template **in the lab**:

```bash
kubectl -n deployment-lab rollout restart deployment/replica-web
kubectl -n deployment-lab rollout status \
  deployment/replica-web --timeout=180s

kubectl -n deployment-lab get replicasets -l app=replica-web
kubectl -n deployment-lab get pods -l app=replica-web -o wide
kubectl -n deployment-lab rollout history deployment/replica-web
```

`rollout restart` changes a Pod template annotation to trigger a rollout. This is an imperative command; when using GitOps, understand it can create drift on the live object.

After the rollout, Pod names and IPs change; **Service name and ClusterIP do not need to change** just because Pods were replaced. Re-test through the Service to verify the new endpoint chain.

### 11.3. Meaning of `maxSurge: 1`, `maxUnavailable: 0`

For a Deployment desiring three Pods:

- `maxSurge: 1`: the controller may temporarily allow up to roughly **four** Pods within rollout bounds, spinning up a new Pod before scaling down an old one.
- `maxUnavailable: 0`: aims to keep three available Pods while the rolling update **proactively adjusts** replica counts.
- If nodes lack capacity for the surge Pod, the rollout may wait.
- If new Pods fail readiness, the controller cannot complete the rollout as expected.
- `maxUnavailable: 0` **does not strictly guarantee zero downtime** during node failures, faulty readiness probes, network errors, or unexpected app disruptions.

For strict availability requirements, combine multi-node/zone spread, PDBs for appropriate voluntary disruptions, load testing, graceful shutdown, and SLO monitoring. PDBs **do not replace** a Deployment's rolling update strategy.

### 11.4. `rollout status` and `progressDeadlineSeconds`

`progressDeadlineSeconds: 180` in the example governs how the Deployment controller detects stalled rollouts. When exceeded, the Deployment can report `Progressing=False` with reason `ProgressDeadlineExceeded`.

This **does not auto-rollback**. Operators must examine Pod Events, image, readiness, quotas, and capacity, then either fix and reapply the manifest or roll back per runbook.

### 11.5. Rollback Only Covers Part of the System

In some cases you can run:

```bash
kubectl -n deployment-lab rollout history deployment/replica-web
kubectl -n deployment-lab rollout undo deployment/replica-web
```

However, `rollout undo` primarily reverts the Deployment's retained Pod template revision. It does not automatically revert Services, ConfigMaps, Secrets, PVCs, data, or applied database migrations.

If GitOps manages the Deployment, reconcile **Git source and cluster state** after an incident; otherwise, unwanted configuration may be reapplied.

---

## 12. Intentional Fault Test: Wrong Service Selector

This scenario is especially illuminating: **the Deployment still reports `READY 3/3`, yet the Service has no matching backends**.

> Run only in the lab namespace, keeping a good `replica-web.yaml` copy to restore. Never do this in a user-facing environment.

### 12.1. Inject the fault in a controlled way

In the **Service section** of `replica-web.yaml`, change:

```diff
 spec:
   type: ClusterIP
   selector:
-    app: replica-web
+    app: replica-web-wrong
```

**Do not change** the Deployment selector or Pod labels. Reapply:

```bash
kubectl apply -f replica-web.yaml
kubectl -n deployment-lab get deployment replica-web
kubectl -n deployment-lab describe service replica-web
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
```

### 12.2. Interpretation

- Deployment and ReplicaSet still manage the Pods labeled `app: replica-web`.
- The Service now selects `app: replica-web-wrong`; zero Pods match.
- The Service can still resolve via DNS to its ClusterIP, yet it has no backends.
- EndpointSlices for the Service may be absent or contain zero matching endpoints depending on update timing and representation.
- `wget http://replica-web/` from the client fails or hits timeout/connection errors, even while direct Pod IPs still serve HTTP.

Takeaway: **a Service selector is a separate contract**. Naming a Deployment `replica-web` with three Ready Pods does not automatically wire it to a Service of the same name.

### 12.3. Restore and verify

Change the Service selector back to:

```yaml
selector:
  app: replica-web
```

Then run:

```bash
kubectl apply -f replica-web.yaml
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml
kubectl -n deployment-lab exec http-client -- \
  wget -qO- http://replica-web/
```

Verify EndpointSlice ready conditions recovered before concluding the Service works. If the Service still fails, inspect DNS, `targetPort`, NetworkPolicies, and the Service dataplane rather than scaling replicas higher.

### 12.4. Another Common Mistake: Wrong `targetPort`

If the Service specifies `targetPort: 8080` while NGINX only listens on 80, the Service can still list Pod IPs as backends while requests fail to reach the listening process. To diagnose:

1. Check `Service.spec.ports[]`.
2. Check `containers[].ports` to see declared ports (remembering that declaration alone does not open a port).
3. Exec into the container or check app logs to confirm which port the process actually listens on.
4. Test `http://POD_IP:80` directly.
5. Restore `targetPort: http`/80 to match the app.

Do not assume an EndpointSlice having entries means the target port is correct.

---

## 13. Layered Troubleshooting: Pod, ReplicaSet, Deployment, Service

### 13.1. Initial diagnostic commands

```bash
# Workload and Service status
kubectl -n deployment-lab get deployment,replicaset,pods,service -o wide

# Deployment and rollout
kubectl -n deployment-lab describe deployment replica-web
kubectl -n deployment-lab rollout status deployment/replica-web \
  --timeout=180s

# Pods and Events
kubectl -n deployment-lab get pods -l app=replica-web --show-labels
kubectl -n deployment-lab get events --sort-by=.lastTimestamp

# Service selector and backends
kubectl -n deployment-lab describe service replica-web
kubectl -n deployment-lab get endpointslices \
  -l kubernetes.io/service-name=replica-web -o yaml

# App logs once container is created
kubectl -n deployment-lab logs deployment/replica-web \
  -c nginx --tail=100
```

When a Deployment has multiple Pods and you need to distinguish per-replica errors, **target specific Pod names** rather than reading logs from an arbitrary Pod:

```bash
kubectl -n deployment-lab get pods -l app=replica-web
kubectl -n deployment-lab describe pod TEN_POD_THUC_TE
kubectl -n deployment-lab logs TEN_POD_THUC_TE -c nginx --tail=100
```

`kubectl logs deployment/...` picks one Pod in a client-specific way; it is not a replacement for log aggregation across all replicas.

### 13.2. Symptom → Inspection Table

| Symptom | Priority layer | What to inspect |
| --- | --- | --- |
| Deployment `0/3 READY`, no Pods yet | API/controller, selector, quota, Events | `describe deployment`, ReplicaSet Events, admission, permissions |
| Pod `Pending`, `FailedScheduling` | Scheduler/node capacity | Requests, taints, affinity, quota, topology |
| Pod stuck in `ContainerCreating` | Kubelet/runtime/CNI/CSI | Events, sandbox, volumes, image pull |
| Pod `ImagePullBackOff` | Image/registry/credentials | Image tag/digest, pull secret, node network |
| Pod `CrashLoopBackOff` | Process, liveness, config, OOM | `logs --previous`, Pod Events, exit code, resources |
| Pod `Running` but `0/1 Ready` | Readiness/app dependencies | Probe path/port, listener, logs, dependencies |
| Deployment `3/3` but Service has no endpoints | Service selector or EndpointSlice | `get pods --show-labels`, `describe svc`, EndpointSlice |
| Service DNS resolves yet HTTP fails | Dataplane/targetPort/backend/policy | Service ports, EndpointSlice, direct Pod IP |
| Only some Pods respond | Per-replica failure or cross-node network | Test each Pod IP, `NODE`, logs/Events |
| `kubectl port-forward service` always hits one Pod | Normal port-forward behavior | Test via ClusterIP from a client Pod instead of assuming a bug |
| Rollout waits long despite new Pod created | Pod readiness/capacity | `describe deployment`, maxSurge, progress deadline |
| After scaling, Ready Pods remain insufficient | Scheduler/quota/health/app | Compare desired/current/ready and Events |
| Service accepts requests yet returns HTTP 500 | Application/dependencies | Logs/traces/error metrics; Pods/Service infra may be healthy |
| Pod replaced after deletion | Expected ReplicaSet behavior | Check Pod owner, replicas, EndpointSlice |

### 13.3. Distinguishing `Pending` from `Running` but Not Ready

**Case A: Pod unscheduled**

```text
Pod status: Pending
Event: FailedScheduling
```

Likely due to insufficient CPU/memory requests, missing tolerations for taints, node selector/affinity, or volume topology. Adding more replicas creates more Pods, **not more node resources**; only a node autoscaler (if present) or cluster scaling can add capacity.

**Case B: Pod Running, readiness failing**

```text
Pod phase: Running
Container: Running
Ready: False
```

Inspect HTTP readiness path/port, listening socket, app initialization, `startupProbe` if any, dependencies, and logs. Having a running container does not mean the Service should route traffic to it.

### 13.4. Observed Data Has Latency

Controllers update the Kubernetes API asynchronously; the EndpointSlice controller updates backends in response to Pod/Service changes. For a few seconds after applying, scaling, or terminating Pods, you may observe:

- Deployment desired is updated while ReplicaSet has not scaled yet.
- Pod has an IP while readiness is not yet passing.
- Pod is Ready while EndpointSlice is still updating.
- EndpointSlice is updated while clients reuse old TCP connections.

When debugging, note **timestamps**, read Events, and observe for a reasonable interval before declaring transient lag a bug. Avoid repeatedly deleting/recreating objects while the system is converging normally.

### 13.5. If DNS Fails, Which Layer Do You Test?

Example:

```bash
kubectl -n deployment-lab exec http-client -- nslookup replica-web
kubectl -n deployment-lab exec http-client -- wget -qO- http://replica-web/
```

Analysis:

1. `nslookup` fails while direct Pod IP succeeds → prioritize checking DNS Pods, CoreDNS, and network path to DNS.
2. DNS succeeds, ClusterIP fails, direct Pod IP succeeds → check Service dataplane, selector, ports, EndpointSlices, and policies.
3. DNS succeeds, EndpointSlices are Ready, yet direct Pod IP fails → check CNI/routing/NetworkPolicy and the application.
4. Pod IP works from one node but not another → check cross-node networking, firewalls, routes/MTU, and Pod placement.
5. HTTP 500 on a working connection → start with application/dependencies rather than changing Service selectors.

---

## 14. ReplicaSet and Deployment in Operational Design

### 14.1. Why Not Usually Create ReplicaSets Directly?

You *can* create a ReplicaSet via an `apps/v1` manifest, yet a ReplicaSet mainly maintains Pod counts. Deployment adds rollout/revision management and template updates via update strategies.

For stateless web/API services needing releases, the standard chain is:

```text
Deployment → ReplicaSet → Pod
```

Do not manually create a ReplicaSet and also create a Deployment selecting the same labels, as controllers may fight over ownership/selectors or behave unexpectedly.

When not to use a Deployment?

- **StatefulSet** for workloads needing stable Pod identities and persistent storage per ordinal.
- **DaemonSet** to run Pods across eligible nodes, such as node agents.
- **Job/CronJob** for finite or scheduled tasks.
- **Standalone Pod** can suffice for tiny experiments, but is not a long-term strategy for services requiring self-healing.

### 14.2. `replicas: 3` Does Not Equal Three Failure Domains

Three Pods can all land on a single node if no placement constraints exist and that node has capacity. If that node dies, all three backends are temporarily lost together.

To improve distribution, consider **topology spread constraints** or **pod anti-affinity** based on needs and cluster topology.

Example addition to a Pod template:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: replica-web
```

The snippet above is a **Pod spec fragment** to insert under `spec.template.spec`, not a standalone manifest.

`ScheduleAnyway` is a soft preference when the scheduler can satisfy it, **not a guarantee** every replica sits on a distinct node. With hard constraints like `DoNotSchedule`, Pods can remain `Pending` if nodes/topologies cannot satisfy them. Choose settings compatible with your SLO/capacity and test on target clusters.

### 14.3. High Replica Counts Do Not Replace Capacity Planning

Each NGINX Pod in the example requests:

```text
CPU request    = 50m
Memory request = 64Mi
```

For 3 Pods (considering only the NGINX container):

```text
Total CPU request    = 3 × 50m  = 150m
Total Memory request = 3 × 64Mi = 192Mi
```

When scaled to 10 replicas:

```text
Total CPU request    = 10 × 50m  = 500m
Total Memory request = 10 × 64Mi = 640Mi
```

This is the total request **for the example app containers alone**, excluding other workloads, sidecars, Pod overhead, node daemons, and system-reserved resources. The scheduler uses requests and constraints for placement; actual runtime usage/limits may be higher.

Do not set tiny requests just to squeeze more Pods onto nodes: nodes can become overloaded, leading to CPU throttling, OOMs, or degraded performance.

### 14.4. PDB and Rolling Updates Serve Different Purposes

A **PodDisruptionBudget (PDB)** controls certain voluntary disruptions via the Eviction API, such as controlled node drains. A PDB is **not** a tool guaranteeing Pods are never lost, nor does it directly replace a Deployment's `maxUnavailable` during rolling updates.

To minimize disruption, combine:

- Adequate replicas and sensible failure-domain distribution.
- Meaningful readiness probes and graceful termination.
- Sufficient requests/capacity for rolling updates.
- PDBs for appropriate voluntary disruptions.
- Proper Service/Ingress/LB config and client retries/timeouts.
- SLO monitoring and rollback plans.

### 14.5. Clarify the Source of Truth for Replicas

If a Deployment is managed by GitOps, HPA, or release tooling, define who owns `.spec.replicas`.

- If manifests pin replicas, update via PR/review and controlled sync.
- If HPA controls replicas, configure metric-based autoscaling and prevent uncoordinated tools from overwriting it.
- If emergency `kubectl scale` is used, document it and reconcile the source of truth after the incident.
- Never manually edit Deployment-owned ReplicaSets expecting changes to stick.

Kubernetes stores whatever desired state is sent to the API; **it has no awareness of which Git repo is authoritative** without an external GitOps/controller syncing from it.

---

## 15. Reading Telemetry and Building Verification Criteria

### 15.1. Evidence Types Have Different Strengths

| Evidence | What it proves | What it does not prove |
| --- | --- | --- |
| `kubectl apply` succeeds | API accepted create/update request | Pods are running, app is healthy, Service serves |
| `Deployment.spec.replicas=3` | Intent for three replicas | Enough Pods have been created |
| ReplicaSet `CURRENT=3` | Three Pods tracked by RS | All three Pods are Ready |
| Pod `Running` | Pod scheduled to a node and in Running phase | Containers and business logic are healthy |
| Pod `READY 1/1` | Container passes configured readiness check | All features/users succeed |
| EndpointSlice has three `ready` addresses | Service detected matching backends | Network paths to all backends actually work |
| Each Pod IP returns HTTP 200 and Pod name | Each replica serves direct test requests | Service load balancing/Ingress works |
| Service DNS + HTTP succeeds | Path from client to Service and at least one backend works | Every replica receives traffic or meets SLOs |
| Load test + SLI/SLO pass | App path performs under tested scenario | Immunity to future outages or absolute HA |

### 15.2. Lab Acceptance Checklist

After creating and verifying resources, you can check off:

```text
[ ] Correct kubeconfig context and deployment-lab namespace.
[ ] Deployment created successfully; spec.replicas=3.
[ ] ReplicaSet has matching desired/current/ready counts.
[ ] Three distinct Pods exist and are READY 1/1.
[ ] Pod IPs assigned; node recorded for each Pod.
[ ] ClusterIP Service has selector app=replica-web and port 80.
[ ] EndpointSlice has ready backends matching the Pods.
[ ] Client Pod resolves DNS for replica-web.
[ ] Client makes HTTP request via Service and receives served-by=...
[ ] Client calls each Pod IP and receives each Pod's distinct name.
[ ] Scaling increases Pods; backend endpoints update.
[ ] Deleting one Pod in lab triggers ReplicaSet to create replacement Pod.
[ ] After rollout, Service keeps its name and requests still succeed.
[ ] Service selector restored after fault-injection test.
```

These checkboxes represent **lab technical evidence**, not production sign-off—which also requires security, observability, capacity, disaster recovery, TLS, and load/performance testing.

### 15.3. Continuous Monitoring in Real Environments

In production, beyond `kubectl get`, monitor:

- **Desired, available, ready, and updated replicas** over time.
- Request success rates, P95/P99 latency, and error rates per Service/backend.
- Restart counts, `CrashLoopBackOff`/`ImagePullBackOff`, and liveness/readiness failures.
- CPU, memory, throttling, OOMs, node pressure, and Pod scheduling latency.
- EndpointSlice ready endpoint counts and unexpected churn.
- Rollout duration, disruption windows, and node/zone spread.
- Alerts when available replicas stay below SLO thresholds for meaningful periods.

`kubectl top` requires Metrics Server/Metrics API; otherwise use another metrics stack. Never treat `kubectl get` as a complete alerting system.

---

## 16. Extended Exercises

### Exercise A — Distinguishing Pod Count and Ready Count

Suppose:

```text
Deployment desired:    3
ReplicaSet current:    3
Pod Ready:             2
Service ready backend: 2
```

**Question:** Has Kubernetes created enough replica objects? Are three replicas ready to serve?

**Hint:** The ReplicaSet created all three Pod objects, but only two backends are Ready. Inspect `describe pod`/Events/probes for the remaining Pod; scaling replicas higher is rarely the right fix.

### Exercise B — Changing the Service Selector

In the Service, change `app: replica-web` to `app: wrong-value` and reapply. Leave the Deployment unchanged.

**Question:** Why is the Deployment still Ready while client calls via the Service fail?

**Hint:** The Service selector no longer matches Pod labels; Services do not bind to Deployments by name. Inspect EndpointSlices and restore the selector.

### Exercise C — Service Port vs. targetPort

Keep the NGINX Pod listening on port 80, and change the Service to `port: 8080` while keeping `targetPort: http`.

**Question:** Which port must clients call on the Service? Which port does the backend still receive traffic on?

**Hint:** Clients call `replica-web:8080`; the Service forwards to the Pod port named `http`, which maps to 80. Changing the Service port does not change NGINX's listener.

### Exercise D — Two Nodes, Three Replicas

Inspect `kubectl get pods -o wide`.

**Question:** If two Pods run on Node A and one Pod runs on Node B, can the cluster survive losing Node A while keeping at least one replica?

**Hint:** The Pod on Node B can keep serving if Service/network/dependencies remain healthy, but capacity drops to one replica until the scheduler reschedules Pods; true HA requires assessing spread, node resources, and SLOs.

### Exercise E — One Pod Stuck in Image Pull Failure

Suppose a new Pod reports `ImagePullBackOff` after a rollout.

**Question:** Is the ReplicaSet failing at its job? Why won't adding a Service help?

**Hint:** The ReplicaSet is trying to maintain Pods; the error lies with the image/registry/node. A Service only routes traffic to eligible backends—it does not fix images.

### Exercise F — Port-Forward Always Returns the Same Pod Name

You run `kubectl port-forward service/replica-web 8080:80`, then run `curl` 20 times and always see the same `served-by`.

**Question:** Does this prove the Service is not load balancing?

**Hint:** No. Port-forward selects one Pod as the target of the forwarding session. Test via ClusterIP from a client Pod, inspect EndpointSlices, and test individual Pod IPs.

### Exercise G — Scaling from Three to Five via `kubectl scale`

Afterward, the manifest still specifies three replicas.

**Question:** What risk exists when the pipeline/GitOps reruns?

**Hint:** Drift/field ownership or HPA can drive replicas to a different value. Align on a single source of control for replicas and update the manifest if five should be kept.

---

## 17. Post-Practice Resource Cleanup

Before deleting, verify the correct cluster and namespace, **and ensure the namespace exists solely for this lab**:

```bash
kubectl config current-context
kubectl -n deployment-lab get deployments,replicasets,pods,services
kubectl -n deployment-lab get persistentvolumeclaims
kubectl -n deployment-lab get configmaps,secrets
```

Delete the client Pod separately if no longer needed:

```bash
kubectl -n deployment-lab delete pod http-client
```

If keeping the namespace:

```bash
kubectl -n deployment-lab delete deployment replica-web
kubectl -n deployment-lab delete service replica-web
```

Kubernetes cleans up Pods/ReplicaSets owned by the Deployment via owner references and garbage collection, depending on deletion propagation policy and controller speed. Do not assume all related resources vanish instantaneously.

If you created the namespace exclusively and it **contains no shared resources or data to keep**, you can remove the whole namespace:

```bash
kubectl delete namespace deployment-lab
```

**Warning:** Deleting a namespace removes every namespaced resource inside it, including types omitted by `kubectl get all`. PVCs may trigger PV/backend actions per reclaim policy. Never run this on shared namespaces or ones holding important data.

---

## 18. Common Misconceptions

**"Declaring 3 replicas in a Deployment means 3 Pods are always serving."**  
No. `spec.replicas=3` is desired state; scheduler, runtime, probes, quotas, or dependencies can keep Ready counts lower.

**"Three Pods guarantee three nodes or three availability zones."**  
No. The scheduler places Pods based on requests and constraints; if spread is required, configure topology spread/anti-affinity and ensure matching infrastructure.

**"A Service automatically finds the Deployment with the same name."**  
No. A Service selects Pods via its selector and Pod labels; Service names do not bind automatically to Deployment names.

**"Having a ClusterIP means the application is serving."**  
No. A Service can have zero endpoints, unready endpoints, a wrong `targetPort`, or a broken app.

**"`kubectl port-forward service` is enough to verify load balancing."**  
No. Port-forward picks one Pod as a debugging tunnel target and does not replace testing via ClusterIP/normal Service paths.

**"Ten HTTP calls must return all three Pod names."**  
No. There is no strict per-request round-robin guarantee; inspect EndpointSlices and test each Pod directly.

**"A ReplicaSet can replace a Deployment in all situations."**  
A ReplicaSet maintains Pod counts, whereas a Deployment provides convenient rollout/revision lifecycles. For stateless web/API services, Deployment is typically the right choice.

**"Deleting a Pod in a Deployment removes that replica from the configuration."**  
No. The ReplicaSet creates a replacement Pod to return to desired state; to change replica counts, edit `.spec.replicas`.

**"`maxUnavailable: 0` guarantees zero downtime."**  
No. It governs controlled controller behavior during rolling updates; node/network/app failures or flawed readiness probes can still cause outages.

**"Having EndpointSlices guarantees backends work."**  
No. Inspect addresses, conditions, ports, and test the request path. EndpointSlices are discovery data, not synthetic health checks.

---

## 19. Self-Assessment Questions

**1. Why use a Deployment instead of three standalone Pods for a web API?**  
Because Deployment/ReplicaSet maintain desired replicas, replace lost Pods, support rollouts, and manage Pod templates. Three manually created Pods lack this controller loop.

**2. Does Deployment create ReplicaSets or does Service create ReplicaSets?**  
The Deployment controller creates/manages ReplicaSets; Services create neither Pods nor ReplicaSets.

**3. Where does Service selector `app: web` look for labels?**  
On the **Pods' `metadata.labels`**, not the Deployment name and not just the Service's own labels.

**4. `Deployment READY 2/3` while ReplicaSet `CURRENT=3`: how many replicas are serving?**  
Only two Pods meet Ready conditions in observed status. Inspect EndpointSlices and the request path to confirm actual serving backends.

**5. Why does the Service name stay the same after a rolling update even though Pod IPs change?**  
The Service is a persistent object; EndpointSlices/dataplane update backend targets based on selector and readiness.

**6. Service has a ClusterIP yet HTTP requests time out: what should you check?**  
Service selector/ports, EndpointSlice ready addresses, direct Pod IPs, DNS, CNI/NetworkPolicy, app listener, and logs.

**7. Port-forwarding to a Service and calling 10 times always hits one Pod—is that alarming?**  
Not by itself. Port-forward pins a session to one backend; test through ClusterIP from an in-cluster client.

**8. If a Pod is deleted, what restores the count to three?**  
The ReplicaSet controller creates a replacement Pod per the ReplicaSet's desired replicas, while the Deployment manages that ReplicaSet.

**9. If Pods are not `Ready` due to a wrong readiness path, will increasing replicas fix it?**  
No, it does not fix the root cause. Each new Pod will also fail; fix the probe or the application endpoint.

**10. What do `maxSurge: 1` and `maxUnavailable: 0` need to roll out?**  
Spare capacity for the new Pod, working images/routing/probes, and passing availability conditions. This still does not guarantee zero downtime across all failures.

**11. Does scaling from 3 to 5 change the Service IP?**  
Normally no; a Service keeps its ClusterIP while the object exists, only updating its backend list.

**12. Why might two ReplicaSets appear after a rollout?**  
The old ReplicaSet may remain at 0 replicas for revision history, while the new ReplicaSet manages the active Pod template.

**13. When do direct Pod IPs work while the Service fails?**  
When the Service selector matches no backends, `targetPort` is wrong, or Service dataplane / NetworkPolicy issues exist.

**14. To spread three replicas across three nodes, is `replicas: 3` enough?**  
No. Scheduler constraints/topology spread/anti-affinity and at least three eligible nodes with capacity are needed to enforce spread.

**15. Is Pod phase `Running` sufficient to receive traffic?**  
No. Readiness and proper backend conditions are required, along with verifying the request/application path.

**16. HPA increases replicas yet new Pods stay `Pending`—what does that show?**  
HPA adjusts desired replicas; the scheduler still needs nodes meeting requests and constraints. Inspect capacity, quotas, and cluster autoscalers—not just HPA.

**17. Why avoid directly editing a Deployment-owned ReplicaSet to release updates?**  
Deployment owns the source Pod template and rollouts; live ReplicaSet edits can be overwritten by reconciliation or yield unexpected results.

**18. When cleaning up a lab, why avoid `kubectl delete namespace` in shared environments?**  
Because it deletes all namespaced resources inside, potentially disrupting other workloads and causing data loss depending on storage policies.

---

## 20. Summary: Standard Verification Workflow

| Step | Command / Approach | Question to answer |
| --- | --- | --- |
| 1. Confirm target | `kubectl config current-context` | Is this the right cluster and namespace? |
| 2. Declare | Deployment + Service manifest | Do labels/selectors, ports, replicas, and probes match? |
| 3. Validate | `apply --dry-run`, `kubectl diff` as appropriate | Do API/schema/admission accept it? |
| 4. Apply | `kubectl apply -f replica-web.yaml` | Did the API create/update the objects? |
| 5. Deployment | `get/describe deployment`, `rollout status` | Are desired/ready/available/updated converging? |
| 6. ReplicaSet | `get rs` | Are matching Pods present on the right revision? |
| 7. Pods | `get pods -o wide`, `describe pod` | Is each Pod Ready, on which node, any errors/restarts? |
| 8. Service | `get/describe service` | Are ClusterIP, selector, and port/targetPort right? |
| 9. EndpointSlice | `get endpointslices -o yaml` | Are backends and conditions accurate? |
| 10. Individual test | HTTP request to each Pod IP | Can each replica serve directly? |
| 11. Service test | Client Pod calls `http://replica-web` | Do DNS + dataplane + at least one backend work? |
| 12. Resilience | Scale and delete one lab Pod | Do controllers create/replace Pods and Service update backends? |
| 13. Release | `rollout status`, `history`, and smoke test | Does the new Pod template serve cleanly, with a rollback plan? |
| 14. Cleanup | Delete exact lab resources/namespace | Zero impact on other people's resources and data? |

**Conclusion:** A Deployment declares **how many Pods are needed and which version to run**; a ReplicaSet **maintains that Pod count**; a Service provides a **stable entry point** to selected Pods; EndpointSlices reflect current backends. Proper verification moves from **manifest → Deployment/ReplicaSet → each Ready Pod → EndpointSlice → HTTP to each Pod → HTTP via Service**. This approach isolates faults to the right layer, demonstrates self-healing, and supports deploying and updating workloads using desired-state principles with observability and safe operations.

### References

- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Deployments, rollouts, strategies, and ReplicaSets.
- [ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — Maintaining replicas, selectors, and ownership.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service IP, selectors, and target ports.
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — Backend discovery and endpoint conditions.
- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod templates, scheduling, and lifecycle.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Container readiness conditions.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — Node placement and constraints.
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/) — Distributing Pods across nodes/zones.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — Metric-based scaling.
- [kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/) — Inspecting, restarting, and rolling back Deployments.
