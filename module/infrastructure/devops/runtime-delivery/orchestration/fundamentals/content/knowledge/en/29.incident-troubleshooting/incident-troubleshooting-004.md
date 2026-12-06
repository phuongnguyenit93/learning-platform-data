# Service Has No Ready Replicas or Selects the Wrong Set of Workloads

In Kubernetes, a Service provides a stable address for clients to reach a group of Pods. A Service typically selects Pods using a label selector, after which Kubernetes updates EndpointSlices to store the matching backend addresses. When a Service has no Ready backends, clients may encounter connection errors, timeouts, or missing endpoints. When a selector is too broad or incorrect, the Service may route traffic to Pods belonging to another application, an unintended version, or an incompatible component.

From the client side, these two incidents can look similar: requests fail or return wrong responses. Diagnostics must cleanly separate three layers: **whether the workload created enough Pods**, **whether the Pods are Ready**, and **whether the Service selects the right Pods**. Only then should you inspect ports, DNS, and network paths. Scaling up replicas will not fix a wrong selector; changing a selector arbitrarily can cause the Service to continue selecting the wrong workloads.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to trace the path from Service to Pod, read Deployment/ReplicaSet/Pod and EndpointSlice states, diagnose missing Ready backends or misselected workloads, and restore the service with small, verifiable changes.

## 1. How Does a Service Route to Pods?

A Service is an API object providing a stable access endpoint for a set of backends. For a standard Service with a selector, a Kubernetes controller finds Pods in the same namespace whose labels match the selector and updates the corresponding EndpointSlices.

~~~mermaid
flowchart TD
    A["Client calls Service DNS or ClusterIP"] --> B["Service"]
    B --> C["Service selector"]
    C --> D["Pod labels in same namespace"]
    D --> E["EndpointSlice"]
    E --> F{"Endpoint Ready?"}
    F -->|"Yes"| G["Backend Pod receives traffic"]
    F -->|"No / no Pods"| H["No suitable backend"]
    G --> I["Container and application port"]
~~~

This flow involves distinct components:

- **Deployment/StatefulSet/DaemonSet:** controllers that manage desired state and create Pods.
- **Pod labels:** attributes that the Service selector uses to select backends.
- **Service selector:** the set of label conditions a Pod must match.
- **EndpointSlice:** the list of backend addresses, ports, and conditions used by the Service.
- **Readiness:** determines whether a Pod is ready to receive traffic.
- **Service port/targetPort:** maps the port called by clients to the port on the endpoint.

A Service selector selects Pods, not Deployments or ReplicaSets. A Pod can be selected by a Service even if it does not belong to the Deployment the operator assumes the Service serves, provided the Pod's labels match the selector.

### 1.1. Distinguishing Three Easily Confused States

| State | Meaning | Common symptoms |
|---|---|---|
| No replicas | Controller desires 0 Pods or cannot create Pods | Deployment desired replicas is 0, or ReplicaSet cannot create Pods |
| Pods exist but none are Ready | Pods exist but do not meet serving criteria | `READY 0/1`, `Pending`, `CrashLoopBackOff`, probe failures |
| Service selects the wrong Pods | Selector matches unintended Pods or multiple workloads | EndpointSlice contains unexpected Pods; requests hit wrong app/version |

Identify the exact state before fixing anything. If the Deployment has desired replicas set to 0, check HPA, GitOps, and scaling configs. If Pods exist but are not Ready, investigate startup, probes, dependencies, and resources. If EndpointSlices contain the wrong Pods, inspect selectors and labels.

### 1.2. A Service Does Not Create Replicas

A Service only provides an address and selects backends. It does not create Pods, scale Deployments, or repair applications. Replicas are managed by controllers such as Deployment, StatefulSet, or DaemonSet.

If a Service has no endpoints, do not start by blindly increasing replicas. First check whether the selector matches any Pods and whether the selected Pods are Ready.

## 2. Service Selectors and Pod Labels

A Service selector is a key-value map. A Pod must have every key-value pair in the selector to be selected. Conditions within the same selector are combined with AND.

Example Service selector:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
~~~

The Pod must have both labels above. A Pod with `name=catalog` and `component=worker` will not match. A Pod with additional extra labels can still match, because the selector does not require the Pod to have only those two labels.

### 2.1. Labels Should Clearly Identify the Workload

Kubernetes recommends a standard set of labels:

| Label | Purpose |
|---|---|
| `app.kubernetes.io/name` | Application name, e.g., `catalog` |
| `app.kubernetes.io/instance` | Specific instance or installation, e.g., `catalog-prod` |
| `app.kubernetes.io/component` | Component, e.g., `api`, `worker`, `scheduler` |
| `app.kubernetes.io/part-of` | Larger system the application belongs to |
| `app.kubernetes.io/managed-by` | Management tool, e.g., `Helm` |
| `app.kubernetes.io/version` | Application version, for observability and traceability |

A Service selector should typically select a stable combination that distinguishes application, instance, and component. Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog-prod
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The Deployment Pod template needs matching labels:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/instance: catalog-prod
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/instance: catalog-prod
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "2.4.1"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
~~~

The Service selector does not necessarily need to include the version label. During a rolling update, the Service usually needs to select both old and new Pods until the rollout completes. Including a specific version in the selector restricts the Service to one version; that should only be an intentional choice for canary or dedicated routing.

### 2.2. Overly Broad Selectors Can Pick Up the Wrong Workloads

A Service with only `app=api` in its selector may accidentally select `catalog-api`, `billing-api`, and a test Pod if all of them carry that label. Its EndpointSlice will then mix incompatible backends.

Avoid generic labels like `app=api`, `tier=backend`, or `env=prod` as the sole selector in shared namespaces. Combine `name`, `instance`, and `component` to scope the backend set precisely.

### 2.3. Deployment Selectors Differ from Service Selectors

A Deployment has `selector.matchLabels` to identify Pods belonging to the ReplicaSets it manages. A Deployment's selector must match the labels in its Pod template and is immutable once created.

A Service has its own `spec.selector` to find Pods that serve traffic. A Service selector can match Pods from multiple controllers if their labels match; it is not bound to the Deployment's `ownerReference`.

Therefore, check both:

- Does the Deployment selector match its Pod template?
- Does the Service selector pick only the Pods of the intended workload?
- Is another Deployment using overlapping labels?
- Are manual Pods or old Pods still present with the same labels?

Do not try to modify an existing Deployment's selector arbitrarily, because that field is immutable. Changing a Deployment's identity labels requires replacing the workload or migrating in a controlled manner.

## 3. Why Does a Service Have No Ready Backends?

For a Service with a selector, endpoints may be missing or unready for many reasons:

- No Pods in the namespace match the selector.
- The Deployment/StatefulSet has desired replicas set to 0.
- The controller cannot create Pods due to quotas, admission, or configuration errors.
- Pods are `Pending` due to insufficient CPU/memory, taints, affinity, or PVCs.
- Containers fail to start, are stuck pulling images, or are in `CrashLoopBackOff`.
- Readiness probes are failing.
- Pods are being deleted / `Terminating`.
- Pod readiness gates are not satisfied.
- The Service selector has a typo or case mismatch in a key or value.
- The Service and Pods are in different namespaces.

A `Running` Pod is not necessarily `Ready`. `Running` reflects the Pod's phase; `Ready` is a condition indicating the Pod meets serving criteria. Services normally exclude non-Ready endpoints from standard backend sets.

### 3.1. Reading Deployments and ReplicaSets

Start at the controller to inspect desired/current/available replicas:

~~~bash
kubectl get deployment -n production
kubectl describe deployment catalog-api -n production
kubectl get rs -n production -o wide
kubectl rollout status deployment/catalog-api -n production
~~~

Key fields to inspect:

- `DESIRED`: requested replica count.
- `CURRENT`: Pods currently managed by ReplicaSets.
- `READY`: Pods with condition `Ready`.
- `AVAILABLE`: Pods counted as available per `minReadySeconds`.
- `UP-TO-DATE`: replicas running the latest Pod template.

If `desired=3` and `current=0`, inspect ReplicaSet events and admission/quotas. If `current=3` and `ready=0`, inspect Pod statuses, container states, and probes. If `ready=3` but `available` is low, check `minReadySeconds` and when Pods transitioned to Ready.

### 3.2. Pending Pods Are Not a Service Selector Error

A `Pending` Pod usually means the scheduler has not found a suitable node or the Pod is not yet bound to a node. The Service lacks endpoints because no Ready Pods exist yet.

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Look for `FailedScheduling` and causes such as `Insufficient cpu/memory`, untolerated taints, unmatched node affinity, volume topology, or quota/admission issues. Increasing replicas when capacity is exhausted only creates more Pending Pods without restoring the service.

### 3.3. Containers Not Starting or Restarting Repeatedly

Check image pulls, commands, args, environment, Secrets/ConfigMaps, volume mounts, and logs:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production -c api
kubectl logs <pod-name> -n production -c api --previous
kubectl get pod <pod-name> -n production -o yaml
~~~

If image pulls fail, Pods enter `ImagePullBackOff` or `ErrImagePull`. If the process exits immediately, inspect exit codes and logs. If containers are `OOMKilled`, check memory limits and peak usage. These states keep Pods unready so the Service has no ready backends.

## 4. Readiness Probes Determine Whether Pods Receive Traffic

The readiness probe checks whether a container is ready to serve requests. When readiness fails, the Pod's `Ready` condition becomes false; the corresponding endpoint is typically marked unready so Services stop routing standard traffic to it.

The three probes serve different goals:

| Probe | Goal | When it fails |
|---|---|---|
| `startupProbe` | Give slow applications time to start | Kubelet keeps checking startup; restarts container if failure threshold is exceeded |
| `livenessProbe` | Detect stuck or unrecoverable processes | Kubelet restarts container after failure threshold |
| `readinessProbe` | Determine whether the container can receive traffic | Pod is NotReady; endpoint does not receive standard traffic |

Example:

~~~yaml
containers:
  - name: api
    image: registry.example.com/catalog-api:2.4.1
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
~~~

Paths and ports are illustrative; the application must actually expose those endpoints. Do not reuse the same endpoint for all probes if their health semantics differ.

### 4.1. Readiness Failure Can Be Correct Behavior

If an application cannot connect to its database or has not finished loading an essential cache, its readiness probe should fail to avoid receiving traffic prematurely. Once the dependency recovers and the application becomes Ready, the endpoint is restored.

However, if a readiness probe depends on a non-essential service, an outage in that dependency can knock every replica out of the Service even when they could still serve partial functionality. Design readiness to reflect real serving capacity and essential dependencies.

### 4.2. Misconfigured Probes

Common issues:

- Wrong path or port.
- Application binds only to `127.0.0.1` while traffic must arrive via the Pod IP.
- Timeout is too short for normal processing times.
- Probe starts before the application completes initialization.
- Health endpoint calls a slow or easily overloaded dependency.
- HTTP status falls outside the success range expected by the probe.
- Named port in the probe does not exist or is misspelled.

When all replicas are `NotReady` simultaneously, inspect the most recent changes in image, config, Secrets, and probes. Do not delete a readiness probe just to force endpoints to appear; doing so routes traffic to unready Pods.

### 4.3. minReadySeconds and Readiness Gates

Deployments use `minReadySeconds` to require a Pod to stay Ready for a minimum duration before counting as Available. This affects the Deployment's `AVAILABLE` count, though Services do not necessarily wait out `minReadySeconds` before routing to a Ready endpoint.

Pod readiness gates add conditions beyond container readiness. If a gate condition is not satisfied, the Pod remains unready even when containers are running. Check Pod conditions and controller statuses to see which condition is blocking readiness.

## 5. EndpointSlice Is the Evidence of What a Service Selects

EndpointSlices store the backend addresses for a Service. They are the modern resource for inspecting endpoints; the legacy Endpoints API may still appear in tools and `kubectl` commands, but EndpointSlices are used to scale and manage endpoints more efficiently.

Inspect the Service and EndpointSlices:

~~~bash
kubectl get svc catalog-api -n production -o yaml

kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api

kubectl describe svc catalog-api -n production

kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog,app.kubernetes.io/instance=catalog-prod,app.kubernetes.io/component=api \
  -o wide
~~~

If the EndpointSlice has no backend addresses, check the selector, namespace, and Pod matching. If it has addresses but `Ready=false`, investigate Pod readiness and terminating status. If endpoints point to the wrong Pods, check labels and selectors.

### 5.1. EndpointSlice Conditions

An EndpointSlice endpoint can carry these conditions:

- `ready`: whether the endpoint is ready to receive normal traffic.
- `serving`: whether the endpoint is currently serving; useful when an endpoint is terminating.
- `terminating`: whether the endpoint is in the process of shutting down.

Clients and proxies handle endpoints based on conditions and routing policies. Do not merely count IP addresses; inspect conditions and match them against the corresponding Pods.
If the `ready` condition is omitted/null, consumers may treat the endpoint as ready for backward compatibility; during investigation, inspect both the actual condition fields and Pod status rather than assuming an omitted field means false.

For standard Services, unready endpoints are not used as Ready backends. `publishNotReadyAddresses` alters how unready endpoints are published; do not enable it as a generic workaround.

### 5.2. Cross-Referencing Endpoint IPs with Pods

EndpointSlices contain Pod IPs. Use the Pod list to find the Pod holding each IP and verify its labels, namespace, owner, node, and readiness:

~~~bash
kubectl get pods -n production -o wide
kubectl get pods -n production --show-labels
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
~~~

If an EndpointSlice holds an IP no longer present in the Pod list, wait briefly for the controller to update and re-check. If the stale IP persists, inspect the controller manager, API events, and control plane component API permissions.

### 5.3. A Service May Have Multiple EndpointSlice Objects

A Service with many backends can span multiple EndpointSlice objects. Never assume there is only one object. When checking, query all EndpointSlices matching `kubernetes.io/service-name` and aggregate their endpoints, ports, zones, and conditions.

## 6. Service Selects the Wrong Set of Workloads

A Service may have endpoints that are all Ready yet still serve the wrong application. That is a selector/label problem, not a readiness problem.

Causes:

- Selector uses only a generic label such as `app=api`.
- Multiple Deployments share the same labels in the same namespace.
- Old Pods or ad-hoc test Pods still exist with matching labels.
- Helm charts or Kustomize overlays override labels inconsistently.
- Service selector omits `instance` or `component`.
- Service was created in a different namespace from the intended workload.
- Canary and stable labels were not separated by design.

### 6.1. Identifying Which Pods Actually Match the Selector

Read the Service selector:

~~~bash
kubectl get svc catalog-api -n production \
  -o jsonpath='{.spec.selector}'
~~~

List Pods matching that selector:

~~~bash
kubectl get pods -n production \
  -l app=api \
  --show-labels \
  -o wide
~~~

Then inspect the EndpointSlices to confirm whether those matching Pods are indeed the active backends. If the Service selector is only `app=api`, search for every workload using that label, including Pods managed by other Deployments.

### 6.2. Using Labels to Separate Instance and Component

Example of a single product with both an API and a worker:

~~~yaml
# API Pod labels
labels:
  app.kubernetes.io/name: checkout
  app.kubernetes.io/instance: checkout-prod
  app.kubernetes.io/component: api
---
# Worker Pod labels
labels:
  app.kubernetes.io/name: checkout
  app.kubernetes.io/instance: checkout-prod
  app.kubernetes.io/component: worker
~~~

The API Service selects only `component=api`. Worker Pods are excluded from the API endpoints even though both belong to the `checkout` application.

### 6.3. Avoiding Version-Based Selectors When Unneeded

If a Service selector requires `version=2.4.1`, Pods from version `2.4.2` during a rollout will not be selected until the selector is updated. Conversely, if a Service is meant to span multiple versions during a rolling update, the version label should not be in the selector.

For canary setups, create a separate Service/selector or use Gateway/Ingress/service-mesh routing explicitly. Do not rely on a broad label selector to simulate traffic splitting without a clear design.

### 6.4. Changing a Deployment Selector Can Orphan Pods

A Deployment selector is immutable. If it does not match the Pod template at creation, the API server rejects the object. If labels on a running Pod are changed manually, the ReplicaSet may stop recognizing that Pod and spawn a replacement Pod.

Do not manually edit labels on controller-managed Pods to "make the Service see them." Update templates/labels in the source of truth and let the controller roll out changes properly. If a Deployment's selector must change, create a new Deployment and switch the Service over in a controlled manner.

## 7. Separating Endpoint Errors from Port and Network Errors

Having Ready endpoints in a Service does not guarantee clients can connect. If EndpointSlices are valid yet requests still fail, inspect ports, app listeners, DNS, and networking.

### 7.1. port and targetPort

- `port` is the port clients call on the Service.
- `targetPort` is the port on the backend Pod to which the Service forwards traffic.
- `nodePort` is used with `NodePort` or `LoadBalancer` Services as configured.
- A named `targetPort` must match the port name declared on the target container.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

The Pod must declare a port named `http` or the application must actually listen on the mapped port. `containerPort` is descriptive metadata and assists tooling; declaring `containerPort` does not open a listening socket by itself.

### 7.2. The Application Must Bind to the Right Address

If the server binds only to `127.0.0.1` inside the container's network namespace, requests arriving via the Pod IP through a Service cannot connect. For services accessed over the Pod IP, the application generally needs to bind to `0.0.0.0` or the appropriate interface address.

Check logs/config and inspect inside the container if the image includes network tools:

~~~bash
kubectl exec -n production <pod-name> -c api -- sh -c "ss -lnt"
~~~

Minimal images may lack a shell or `ss`; use an ephemeral debug container or approved debugging tools.

### 7.3. NetworkPolicy and the Dataplane

If EndpointSlices and ports are valid yet traffic times out, check:

- Ingress NetworkPolicies in the backend namespace.
- Egress NetworkPolicies in the client namespace.
- Whether the CNI supports and actively enforces NetworkPolicies.
- Errors in kube-proxy or the eBPF service dataplane.
- Node routing, conntrack, firewalls, and security groups.
- Pod/node DNS and CoreDNS if clients use Service DNS.
- `externalTrafficPolicy` or `internalTrafficPolicy` if traffic is restricted to the local node.

A NetworkPolicy can block traffic even when a Service has healthy endpoints. EndpointSlices describe backends; they do not prove packets can traverse the network to reach them.

### 7.4. Testing from a Client Pod

Use or launch an approved debug Pod in the same namespace/network context to test DNS and connectivity:

~~~bash
kubectl exec -n production <client-pod> -- nslookup catalog-api
kubectl exec -n production <client-pod> -- \
  wget -S -O- http://catalog-api:80/health/ready
~~~

The client image may lack `nslookup`/`wget`; use equivalent tools. Test both the short DNS name and FQDN when needed:

~~~text
catalog-api.production.svc.cluster.local
~~~

If ClusterIP works while DNS fails to resolve, focus on CoreDNS and DNS policies. If DNS resolves while ClusterIP times out, inspect the dataplane, policies, and endpoint ports. If TCP connects but HTTP returns errors, investigate the application and its dependencies.

## 8. Special Service Types

Not every Service populates endpoints automatically from a Pod selector.

### 8.1. Selectorless Services

A Service without `spec.selector` does not automatically select Pods. Its EndpointSlices may be managed manually or by an external controller. This pattern is common when backends sit outside the cluster or require custom mapping.

When seeing an empty or absent selector, do not immediately assume the Service is broken. Check who created the EndpointSlice, its `ownerReferences`, and whether the backend addresses are valid.

### 8.2. ExternalName

A `Service` of type `ExternalName` returns a DNS CNAME pointing to an external hostname. It does not use a selector to create Pod endpoints like a standard ClusterIP Service. Verify the DNS record, hostname, and upstream reachability.

### 8.3. Headless Services

A headless Service uses `clusterIP: None`. DNS typically returns individual endpoint addresses rather than a single virtual ClusterIP. This is common for StatefulSets and direct Pod discovery.

For headless Services, check EndpointSlices, DNS records, and readiness. `publishNotReadyAddresses` may be used in certain peer-discovery models, though clients must handle connecting to unready Pods. Do not enable this option if the goal is to route traffic only to Ready backends.

### 8.4. Local Traffic Policy

`externalTrafficPolicy: Local` or `internalTrafficPolicy: Local` restricts traffic to endpoints on the local node for that traffic context. A Service may have endpoints cluster-wide, yet the node receiving traffic lacks a local endpoint.

Distinguish this from a Service having no endpoints globally. Check Pod placement, ingress nodes, and routing policies before altering selectors.

## 9. Incident Troubleshooting Workflow

Work from broad scope down to specific components. Capture state before editing so evidence is preserved.

### Step 1: Identify the Service and Impact Scope

~~~bash
kubectl get svc -n production
kubectl describe svc catalog-api -n production
kubectl get pods -n production -o wide
~~~

Confirm namespace, Service name, type, selector, ports, and when errors started. Ask whether all clients or only a subset are affected; a Service may work internally while failing through ingress or an external load balancer.

### Step 2: Inspect EndpointSlices

~~~bash
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api

kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
~~~

Classify the findings:

- No EndpointSlice or no addresses: check selector, namespace, and controller.
- Addresses exist with `Ready=false`: check Pod conditions/readiness.
- Endpoints point to the wrong Pod IPs: check labels and selectors.
- Endpoints are correct and Ready: move on to checking ports/network.

### Step 3: Verify Pods Matching the Selector

Read the selector from the Service YAML, then pass those exact key-value pairs into `get pods`. Check labels and owners of each Pod. Match Pod IPs in EndpointSlices against the Pod list.

Never test with a guessed selector. Copy the exact selector from the live object to see what the Service actually selects.

### Step 4: Check Controllers and Replicas

~~~bash
kubectl get deployment,statefulset,daemonset -n production
kubectl describe deployment catalog-api -n production
kubectl get rs -n production
kubectl rollout status deployment/catalog-api -n production
~~~

Verify desired replicas, current replicas, available replicas, and rollout status. Check HPA if replicas are scaled automatically:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
~~~

If GitOps manages the workload, inspect desired state in the repository and sync status. Manual edits may be reconciled away by the controller.

### Step 5: Check Pod Readiness and Container States

~~~bash
kubectl get pods -n production --show-labels
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production -c api
kubectl logs <pod-name> -n production -c api --previous
~~~

Look for probe failures, image pull errors, crash loops, `OOMKilled`, volume errors, missing Secrets/ConfigMaps, and scheduling events. If all Pods are `NotReady`, look for shared changes like config, image, dependencies, or policies.

### Step 6: Check Ports and Connectivity

If endpoints are valid and Ready, verify Service `port`, `targetPort`, named ports, protocol, and app listeners. Then inspect DNS, NetworkPolicy, CNI/dataplane, and firewalls.

### Step 7: Fix the Smallest Root Cause

- Wrong selector: fix source manifest/chart to select the right labels.
- Pod not Ready: fix probe/config/dependency or recover the application.
- Insufficient replicas: restore controller desired state and capacity.
- HPA scaled to 0: check metrics, `minReplicas`, and whether the cluster/version enables an appropriate scale-to-zero mechanism; do not assume all HPAs are allowed to scale to 0 replicas.
- Wrong port: fix `port`/`targetPort` or the app listener.
- NetworkPolicy blocking: update the policy with minimal scope rather than opening all traffic.

### Step 8: Verify and Monitor

After making changes, verify EndpointSlices contain the right Ready backends, Service DNS/ClusterIP works, requests hit the right application, and error rates and latency recover. Monitor long enough to catch probe flapping or controllers repeatedly modifying desired state.

## 10. Example: Service Selects Both API and Worker

A namespace contains two Deployments belonging to the `catalog` application:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        service-app: catalog
        component: api
    spec:
      containers:
        - name: api
          image: example/catalog-api:2.4
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-worker
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-worker
  template:
    metadata:
      labels:
        app: catalog-worker
        service-app: catalog
        component: worker
    spec:
      containers:
        - name: worker
          image: example/catalog-worker:2.4
~~~

If the Service selector uses only `service-app=catalog`, it selects both API Pods and worker Pods. HTTP requests may be sent to worker Pods that are not listening on the HTTP port.

Fix the Service to select the API component:

~~~yaml
spec:
  selector:
    service-app: catalog
    component: api
~~~

This example also illustrates that Deployment selectors and Service selectors can differ. The API Deployment uses `app=catalog-api`, while the worker Deployment uses `app=catalog-worker`; each selector matches its own Pod template labels without overlapping. Both Pod groups share `service-app=catalog` to demonstrate an overly broad Service selector. The Service is fixed by adding `component=api` so it selects only API backends.

In newer systems, standardize labels using `name`/`instance`/`component` rather than relying solely on short `app` and `component` labels.

## 11. Example: Pods Running but Service Has No Ready Endpoints

A Deployment desires three replicas, and all three Pods are `Running` with `READY 0/1`. EndpointSlices list the Pod IPs, but with condition `ready=false`.

Steps:

1. Describe a Pod to read the readiness probe failure.
2. Check container logs and the health endpoint from inside the Pod.
3. Verify the app binds to the correct port and path.
4. Check dependencies that the readiness endpoint relies on.
5. Fix the probe or restore the dependency according to the true cause.
6. Wait for Pods to become Ready and EndpointSlices to update.
7. Send a request via the Service to confirm backends receive traffic.

Never delete a probe just to make EndpointSlices report Ready. Readiness protects clients from Pods that are unable to serve.

## 12. Example: Deployment Has Enough Replicas, Yet Service Still Selects Wrong Pods

The API Deployment has three Ready replicas. The Service uses selector `app=backend` and its EndpointSlice contains six addresses: three API Pods, two worker Pods, and one debug Pod.

The root cause is multiple workloads sharing the `backend` label. Fix the selector to add `instance`/`component` or distinct labels. Before applying the change, check whether any clients rely on the current backend pool; narrowing the selector reduces the active endpoint count immediately.

After updating, verify:

~~~bash
kubectl get pods -n production -l app.kubernetes.io/name=catalog,app.kubernetes.io/component=api
kubectl get endpointslice -n production \
  -l kubernetes.io/service-name=catalog-api \
  -o yaml
~~~

EndpointSlices should contain only the intended API Pod addresses. Run end-to-end requests to confirm traffic no longer reaches worker or debug Pods.

## 13. Making Safe Changes and Avoiding Harmful Workarounds

When production loses endpoints, pressure to restore service quickly is high. Certain actions mask symptoms while widening the blast radius:

- Do not broaden a selector to a generic label just to "find some Pods."
- Do not remove a readiness probe just to force endpoints to appear.
- Do not scale up replicas when the scheduler lacks capacity.
- Do not manually edit labels on controller-managed Pods.
- Do not delete all Pods before identifying a shared root cause.
- Do not attempt to edit an existing Deployment's selector because that field is immutable.
- Do not enable `publishNotReadyAddresses` to work around readiness failures in a standard API.
- Do not open NetworkPolicies across an entire namespace without identifying the needed flow.
- Do not edit live objects if GitOps will immediately revert them; update the source of truth per process.
- Do not use `kubectl port-forward` as proof that the ClusterIP dataplane works; it creates a tunnel through the API server/kubelet to a chosen Pod and bypasses the Service routing path used by in-cluster clients.

For rapid recovery, you can roll back a Deployment to a prior working revision, but verify the Service selector and endpoints afterward. Rolling back an image will not fix a broken selector if the error lives in a modified Service manifest.

## 14. Observability and Alerting for Early Detection

Monitor these signals:

- Deployment available replicas lower than desired replicas.
- Pod `Ready` condition false or rising readiness probe failures.
- Service having zero Ready endpoints.
- Abnormal changes in EndpointSlice endpoint counts.
- Increasing 5xx/timeout error rates and latency.
- Pod restart counts, `CrashLoopBackOff`, and `OOMKilled`.
- Unexpected changes to Service selectors or Pod labels.
- HPA desired/current replicas and metric availability.
- Admission/quota errors blocking new Pod creation.

Configure alerts when critical Services have zero Ready endpoints for a sustained interval, while filtering out selectorless Services or special-purpose Services like `ExternalName`. For headless Services, base alerts on workload-specific semantics.

Combine Kubernetes state metrics with blackbox probes from clients. EndpointSlices showing Ready backends while clients still fail to connect indicates a need to investigate the dataplane, DNS, policies, or ports.

## 15. Incident Troubleshooting Checklist

### When the Service Has No Ready Backends

- [ ] Confirm Service name and namespace.
- [ ] Read `spec.selector` and Service ports.
- [ ] Inspect EndpointSlices via `kubernetes.io/service-name`.
- [ ] Check whether any Pods in the same namespace match the selector.
- [ ] Check Deployment/StatefulSet desired/current/available replicas.
- [ ] Check Pod phase, `Ready` condition, and container states.
- [ ] Check readiness/startup/liveness probes.
- [ ] Read events, logs, and restart reasons.
- [ ] Check quotas, scheduling, PVCs, and image pulls.
- [ ] Verify EndpointSlices transition to Ready after recovery.

### When the Service Selects the Wrong Workload

- [ ] List all Pods matching the current selector.
- [ ] Cross-reference endpoint IPs against Pod names, labels, and owners.
- [ ] Identify other workloads sharing overlapping labels.
- [ ] Add proper `name`/`instance`/`component` labels.
- [ ] Inspect the Service selector and Deployment selectors separately.
- [ ] Avoid putting `version` into the selector if multiple versions must serve simultaneously.
- [ ] Verify Helm/Kustomize/GitOps render consistent labels.
- [ ] Confirm EndpointSlices list only the expected Pods.
- [ ] Send test requests and confirm the right application responds.

### After Recovery

- [ ] Deployment available replicas match desired count.
- [ ] EndpointSlices contain the right Ready backends.
- [ ] DNS and Service ports work from the client context.
- [ ] NetworkPolicies and dataplane allow required flows.
- [ ] Error rate, timeouts, and latency return to normal.
- [ ] GitOps/source of truth reflects the changes.
- [ ] Record root cause, impact, timeline, and preventive measures.

## 16. Common Misconceptions

- **Services create replicas:** Services only select backends; controllers create Pods.
- **A Running Pod is a Ready Pod:** the readiness condition can be false even in `Running` phase.
- **Services select Deployments:** Service selectors match Pod labels, not Deployment objects.
- **An IP in an EndpointSlice means the backend is Ready:** you must read endpoint conditions.
- **Scaling replicas fixes any missing-endpoint issue:** wrong selectors or failing readiness remain broken.
- **Selector `app=api` is always unique enough:** multiple workloads may use that generic label.
- **Deployment selector and Service selector are the same thing:** they serve distinct purposes.
- **Changing a Deployment selector is like changing a Service selector:** Deployment selectors are immutable after creation.
- **`containerPort` opens the port automatically:** the application must actually bind and listen on the port.
- **If a Service has endpoints, NetworkPolicy cannot block it:** endpoint discovery and packet routing are separate layers.
- **If readiness probes fail, remove the probe:** removing probes exposes unready Pods to traffic.
- **Headless Services behave just like ClusterIP Services:** DNS and endpoint semantics differ.
- **Successful port-forward proves ClusterIP works:** `kubectl port-forward` tunnels to a Pod via API server/kubelet and does not validate the Service dataplane.

## 17. Self-Check Questions

1. What mechanism does a Service selector use to find Pods?
2. Why does a Service not create or scale replicas itself?
3. Distinguish between having no Pods, having unready Pods, and a Service selecting the wrong Pods.
4. What information does an EndpointSlice provide about backends?
5. How does a readiness probe differ from liveness and startup probes?
6. Why can a Pod be `Running` while its Service has no Ready endpoints?
7. How do Service selectors and Deployment selectors differ?
8. Why can a selector `app=api` pick up both API and worker Pods?
9. Why should you usually avoid putting a version label into a Service selector?
10. What happens if a Service has no selector?
11. How do Headless Services and `ExternalName` Services differ from ClusterIP Services?
12. When EndpointSlices are accurate yet requests time out, which layers should be checked?
13. Why does `containerPort` not guarantee an application is listening?
14. How do you verify that a Service sends traffic only to the intended set of workloads?

An incident where a Service lacks Ready backends or selects the wrong workload should be diagnosed by tracing controllers, Pod labels, Service selectors, and EndpointSlices. If no Pods exist, investigate desired replicas and controllers; if Pods are not Ready, investigate probes and runtime; if endpoints point to wrong Pods, fix selectors/labels in the source of truth. Only once the backend set is accurate and Ready should you move on to verifying ports, DNS, and networking. This layered approach restores traffic accurately without widening the blast radius of the incident.
