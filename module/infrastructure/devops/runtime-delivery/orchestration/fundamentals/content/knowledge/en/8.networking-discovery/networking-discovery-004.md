# Binding Services to Replica Sets via Labels and Selectors

In Kubernetes, Pods are created and replaced continuously. A Deployment may maintain three or more replicas of an application, yet individual Pod IP addresses are unstable: Pods can be deleted, recreated, or moved to another node. If clients had to remember each Pod's IP, every workload change could disrupt connectivity.

Services solve this problem with a stable access address and a set of endpoints representing eligible Pods. **Labels** attach identifying metadata to Pods; a Service's **selector** uses those labels to locate the right set of Pods to receive traffic. When replica counts or Pod states change, Kubernetes automatically updates EndpointSlices to reflect Pods eligible to serve.

## How Do Labels and Selectors Work Together?

Labels are key/value pairs attached to a Kubernetes object's metadata. Labels can describe the application name, component, environment, operations team, or version. A Pod can carry multiple labels at the same time.

Example:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
    environment: production
```

A selector is a condition for matching objects based on labels. A Service uses `spec.selector` to select Pods in the same namespace. All key/value pairs in the selector must match simultaneously; you can think of them as combined with AND.

For example, the following selector only selects Pods that have both labels:

```yaml
selector:
  app.kubernetes.io/name: catalog
  app.kubernetes.io/component: api
```

A Pod that only has `app.kubernetes.io/name: catalog` without `app.kubernetes.io/component: api` will not be selected. Likewise, if a key's value differs from the selector, that Pod is not part of the target set.

Labels are not resource names and do not establish ownership relationships. A Service does not need to know whether a Pod was created by a Deployment, StatefulSet, or standalone Pod manifest. It only evaluates labels on Pods in the Service's own namespace.

## Services Select Pods and Build Endpoint Sets

For a Service with a selector, the control plane watches matching Pods and maintains the corresponding EndpointSlices. An EndpointSlice holds endpoint addresses and port details needed by cluster networking components to route traffic to backends.

```mermaid
flowchart TD
    A[Client accesses Service address] --> B[Service with selector and stable ClusterIP]
    B --> C[Selector matches labels on Pods in same namespace]
    C --> D[EndpointSlice controller watches matching Pods]
    D --> E[EndpointSlice records endpoint addresses and ports]
    E --> F[Cluster data plane forwards traffic]
    F --> G[Eligible backend Pods receive traffic]
    H[Replicas or readiness change] --> D
    I[Pod labels change] --> C
```

A Service is a stable entry point; an EndpointSlice is the backend list updated according to cluster state. When a Deployment scales up replicas, new Pods carry matching labels and become Ready, and new endpoints are added. When a Pod is deleted, loses Ready status, or stops matching the selector, the EndpointSlice is adjusted accordingly.

A Service selector does not point to a Deployment or ReplicaSet. It selects Pods directly. Therefore, ensure the workload's Pod template produces the labels expected by the Service.

## Designing Consistent Labels in Deployments and Services

A Deployment uses `.spec.selector` to determine which Pods belong to its management scope. The Deployment's selector must match the labels in `.spec.template.metadata.labels`. A Service has its own selector to determine which Pods receive traffic. These two selectors often share a stable set of labels, though they serve two distinct purposes.

The example below creates three replicas for the `catalog` API. Both the Deployment and Service use two stable labels, `app.kubernetes.io/name` and `app.kubernetes.io/component`:

```yaml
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
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/component: api
        environment: production
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog/api:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

In this configuration:

- The Deployment creates and maintains three Pods carrying the labels `catalog` and `api`.
- The Service `catalog-api` selects all Pods in the `production` namespace that have both labels.
- Clients access the Service on port `80`; the Service forwards traffic to the Pod port named `http`, corresponding to container port `8080`.
- The readiness probe determines when the application is ready to serve; unready Pods are not used as normal ready backends for the Service.

The Service does not declare a list of Pod IPs. When replicas scale from three to five, the Service automatically picks up the additional matching Pods once they become ready. During an image rollout, new Pods still join the backend set if they retain the stable labels and pass the readiness probe.

## Choosing Stable Labels for Selectors

Labels used in selectors should describe the stable identity or role of a workload. Common labels following Kubernetes conventions include:

| Label | Typical meaning |
|---|---|
| `app.kubernetes.io/name` | Application name, such as `catalog`. |
| `app.kubernetes.io/component` | Component role, such as `api`, `worker`, or `frontend`. |
| `app.kubernetes.io/instance` | Name of a specific installation instance of the application. |
| `app.kubernetes.io/part-of` | Larger application or system to which the component belongs. |
| `environment` | Environment such as `production`, `staging`, or `development`. |

Avoid placing labels that change with every release into a Service selector if the goal is to serve both old and new versions simultaneously during a rollout. For instance, if the Service selects `version: v2` while new Pods carry `version: v3`, the new Pods will not be selected. This can cause the Service to route traffic only to the old version or end up with no endpoints once the old version is deleted.

A common design practice is using stable labels to identify the application and component, while using version labels for observability, analysis, or serving a dedicated Service when truly required. A Service's selector should represent the exact set of backends clients are meant to call.

## Service Selectors and Workload Selectors Differ

Not all selectors in Kubernetes share the same structure. Deployments use `spec.selector.matchLabels` or `matchExpressions` to determine which Pods they manage. Services use `spec.selector` as a key/value map, corresponding to equality matching.

| Characteristic | Service selector | Deployment selector |
|---|---|---|
| Target objects | Pods in the same namespace | Pods within the Deployment's management scope |
| Structure | Key/value map in `spec.selector` | `matchLabels` and/or `matchExpressions` |
| Matching logic | Every key/value pair must match equally | Supports equality and set-based expressions such as `In`, `NotIn`, `Exists`, `DoesNotExist` |
| Purpose | Determines backends receiving traffic | Determines the set of Pods managed by the Deployment via ReplicaSets |

For example, a Deployment can use an expression-based selector:

```yaml
selector:
  matchExpressions:
    - key: app.kubernetes.io/name
      operator: In
      values:
        - catalog
        - catalog-canary
    - key: app.kubernetes.io/component
      operator: Exists
```

A Service does not support `matchExpressions` inside `spec.selector`. If flexible set-based selection is needed, design labels so that all Pods to be served share a stable key/value pair that the Service can match.

## EndpointSlice and Pod Readiness Status

EndpointSlice is the API resource that stores endpoints for a Service. Kubernetes may create multiple EndpointSlices as the number of backends grows; each slice typically contains endpoints sharing the same port metadata and applicable address family. The label `kubernetes.io/service-name` links an EndpointSlice to its corresponding Service.

EndpointSlices store conditions such as `ready`, `serving`, and `terminating`. Under normal circumstances, a ready endpoint has `ready: true`. This state is influenced by Pod readiness and the endpoint lifecycle. When a Pod is no longer Ready, the Service typically stops sending new traffic to that endpoint. Exact handling when an endpoint is terminating also depends on endpoint conditions and how the data plane processes them.

This explains why a Pod can exist with running containers yet not receive traffic. If the readiness probe fails, the Pod is not considered a ready backend. A readiness probe should reflect the application's actual ability to handle requests rather than merely checking whether a process exists.

Services have a `publishNotReadyAddresses: true` field for special cases requiring unready endpoints to be published, such as certain peer discovery patterns. Do not enable this field for normal application Services without understanding its impact, as clients could send traffic to unready Pods.

You can view a Service's EndpointSlices with:

```bash
kubectl get endpointslices \
  -n production \
  -l kubernetes.io/service-name=catalog-api
```

To view full addresses, ports, and endpoint conditions:

```bash
kubectl describe endpointslice \
  -n production \
  <endpointslice-name>
```

`kubectl get endpoints` remains useful for viewing the legacy compatibility endpoint list, while EndpointSlice is the modern API used for scaling and representing endpoints in Kubernetes.

## Service Port Mapping

Services typically involve three port concepts to distinguish:

- `port`: the port clients use when calling the Service.
- `targetPort`: the destination port on the Pod endpoint. It can be a port number or a container port name.
- `nodePort`: the port opened on nodes when using Service type `NodePort` or `LoadBalancer` in applicable configurations.

Example:

```yaml
ports:
  - name: http
    protocol: TCP
    port: 80
    targetPort: 8080
```

Clients call `catalog-api:80`; traffic is forwarded to port `8080` on the Pod. If `targetPort` is a name, that name must match a container port declared in the Pod template. The application must also actually listen on the corresponding port and appropriate interface.

The `containerPort` field in a Pod spec is primarily descriptive; declaring it does not automatically open a socket or configure firewalls. If a Service has endpoints yet connections fail, check the target port, protocol, application process, and network policies.

## DNS and Stable Access Addresses

For a standard ClusterIP Service, cluster DNS generates stable names based on the Service name and namespace. Pods in the same namespace can call it by a short name such as `catalog-api`; Pods in other namespaces can use a fuller name:

```text
catalog-api.production.svc.cluster.local
```

The full domain name takes the form `<service>.<namespace>.svc.<cluster-domain>`. `cluster.local` is a common default cluster domain, though a cluster can configure another domain.

Clients should use the Service's DNS name or ClusterIP instead of storing Pod IPs. ClusterIP represents the Service; EndpointSlice reflects current backends. When a Pod is recreated and its IP changes, clients continue accessing the same Service name.

## When Does a Service Have No Selector?

A Service may omit a selector when backends are not Pods selected automatically inside the cluster, or when an external system manages the endpoint list. In that case, Kubernetes does not automatically create EndpointSlices from Pod labels for that Service. An operator or external controller must supply appropriate EndpointSlices with the `kubernetes.io/service-name` label to link them to the Service.

The selectorless pattern is useful for maintaining a stable Service name for external services or when endpoints are managed through a separate mechanism. It requires an accurate endpoint update workflow; if stale endpoints are not updated, the Service can route traffic to invalid addresses.

For normal Pod workloads, use a selector so Kubernetes automatically synchronizes endpoints based on Pod labels and status.

## How Do Replica Scaling and Rollouts Affect a Service?

A Service does not need to know a Deployment's replica count. It selects the set of Pods matching its selector at any given moment.

- When scaling from three to five replicas, new Pods are created. Once they carry matching labels and become Ready, endpoints are added.
- When scaling down from five to two, Pods are gradually removed; corresponding endpoints are dropped from the backend set according to the Pod lifecycle.
- During an image rollout, the new ReplicaSet creates new Pods. If labels remain stable, both old and new Pods can serve as backends during the transition once Ready.
- When a Pod ceases to be Ready, its endpoint is no longer treated as a normal ready backend.

This enables rolling updates without requiring clients to update Pod addresses. Still, applications must handle open connections, graceful shutdown, and cross-version compatibility during concurrent execution.

## Troubleshooting When a Service Finds No Backends

If clients cannot reach a Service, determine whether the issue lies in the selector, endpoints, ports, readiness, DNS, or networking. Start with these commands:

```bash
# View Service and selector
kubectl get service catalog-api -n production -o yaml

# View labels on Pods in the namespace
kubectl get pods -n production --show-labels

# Filter Pods using the exact labels required by the Service
kubectl get pods -n production \
  -l app.kubernetes.io/name=catalog,app.kubernetes.io/component=api

# View EndpointSlices attached to the Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=catalog-api -o yaml

# View Pod status and events
kubectl describe pod <pod-name> -n production
```

Common scenarios:

| Symptom | Causes to check |
|---|---|
| Service has no EndpointSlice or no endpoints | Selector does not match Pod labels, Service and Pods are in different namespaces, or no matching Pods exist yet. |
| Pods are selected but endpoints are not Ready | Readiness probe failing, container not ready, or Pods are starting up/terminating. |
| Endpoints have addresses yet connections fail | Mismatched `port`/`targetPort`, application not listening, wrong protocol, or NetworkPolicy blocking traffic. |
| Only some replicas receive traffic | Some Pods are unready, labels differ, or endpoints are excluded by state. |
| Service DNS fails to resolve | Check Service name, namespace, CoreDNS, and client Pod DNS configuration. |
| Service sends traffic to the wrong workload | Selector is too broad or uses generic labels shared by unrelated applications. |

To test DNS from inside the cluster, run a diagnostic Pod with appropriate DNS tools and query the Service name. Example:

```bash
kubectl run dns-check \
  --namespace production \
  --image=busybox:1.36 \
  --restart=Never \
  --rm -it \
  -- nslookup catalog-api.production.svc.cluster.local
```

The diagnostic image must be allowed to pull from the cluster's registry. If the environment does not permit creating temporary Pods, use an approved utility Pod in the namespace.

## Principles for Designing Safe Selectors

When designing labels and selectors for applications, follow these practices:

1. **Use meaningful, stable labels.** Favor application name, component, and instance over transient values.
2. **Synchronize labels between Pod templates and Services.** Verify exact keys and values before deploying.
3. **Keep selectors sufficiently narrow.** Avoid selectors relying solely on generic labels like `app: api` when unrelated workloads might reuse the same value.
4. **Do not unintentionally pin a Service to a single version.** Include version labels in selectors only when explicit traffic splitting is desired, such as canary or blue/green deployments.
5. **Ensure readiness reflects traffic-handling ability.** Running yet unready Pods should not be treated as serving backends.
6. **Inspect EndpointSlices after changes.** Verify addresses, ports, and endpoint conditions during rollouts or label updates.
7. **Manage namespaces consistently.** A Service only selects Pods in its own namespace; selectors cannot aggregate Pods from other namespaces.

## Key Takeaways

A Service provides a stable entry point for clients; the Service's selector matches Pods by comparing key/value label pairs within the same namespace. Kubernetes maintains EndpointSlices according to matching Pods and readiness status, allowing endpoints to update automatically when scaling, rolling out, losing readiness, or deleting Pods.

Design stable labels, specific selectors, accurate port mappings, and appropriate readiness probes. When a Service fails to receive traffic, inspect the selector, Pod labels, EndpointSlices, readiness, ports, DNS, and NetworkPolicy layer by layer to pinpoint the root cause.
