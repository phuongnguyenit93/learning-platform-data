# Namespaces, Labels, and Annotations

## 1. Three Metadata Mechanisms with Distinct Roles

In Kubernetes, namespaces, labels, and annotations all appear in metadata, yet they solve three different problems. A namespace creates a logical boundary for resources. A label is structured data for selecting and grouping resources. An annotation stores supplementary information for tools or operators, and is not used as a selector.

For Spring applications running in Kubernetes, this distinction clarifies how to design `Deployment`, `Service`, `ConfigMap`, `Secret`, and RBAC. Spring Cloud Kubernetes can read or use service, configuration, and Kubernetes resource information; however, libraries inside the application do not alter cluster rules for namespaces, selectors, or metadata.

```mermaid
flowchart LR
    NS[Namespace: logical boundary] --> R[Resources in namespace]
    R --> L[Label: select and group]
    R --> A[Annotation: supplementary info]
    L --> S[Selectors for Service/Deployment/RBAC]
    A --> T[Tools, controllers, observability, and audit]
```

For example, a Pod can belong to namespace `orders-prod`, carry the label `app.kubernetes.io/name: order-service`, and have an annotation containing the build ID. A `Service` uses labels to select Pods; deployment tools use annotations to record revisions; the namespace separates production workloads from staging.

## 2. Namespace Is a Logical Boundary

A namespace is a naming scope and logical administrative boundary for many namespaced resources. Two Deployments with the same name can exist in two different namespaces. When calling the API or using `kubectl`, you must specify the right namespace if the resource is not in the default namespace.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-prod
  labels:
    environment: production
    team: commerce
```

A Deployment in that namespace:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: order-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-service
    spec:
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:1.4.0
```

A namespace is not an absolute network boundary. Pods in different namespaces can still communicate if DNS, Services, and `NetworkPolicy` allow it. Nor does a namespace grant permissions on its own; RBAC `RoleBinding`, `ServiceAccount`, and related policies determine which identities can act on resources.

`ConfigMap`, `Secret`, `Service`, `Deployment`, `ReplicaSet`, and `Pod` are normally namespaced resources. Some resources such as `Node`, `PersistentVolume`, and `ClusterRole` are cluster-scoped. Do not assume that placing a resource into a namespace isolates everything beneath it.

## 3. Names, DNS, and Access Scope

Within a namespace, names of resources of the same kind must follow Kubernetes uniqueness rules. The same Service name can exist in another namespace. Service DNS typically includes both the Service name and namespace, for example:

```text
inventory-service.orders-prod.svc.cluster.local
```

Applications in the same namespace can usually call the short name `inventory-service`. Applications in other namespaces should specify the namespace when names might collide or when the design requires it. Spring Boot can receive this URL via configuration; Spring Cloud Kubernetes only needs to participate when the application requires integrated discovery or load balancing models.

Namespaces also affect RBAC. A `Role` in `orders-prod` only describes permissions within that namespace. A `RoleBinding` referencing that `Role` grants permissions to a `ServiceAccount` within the defined scope. `ClusterRole` and `ClusterRoleBinding` have broader scope; do not grant cluster-wide permissions just because an application needs to read one `ConfigMap` in one namespace.

## 4. Labels Are Data for Selection

Labels are structured key-value pairs attached to objects. Kubernetes and tooling use label selectors to select a set of resources. A `Deployment` uses a selector to link its Pod template; a `ReplicaSet` uses a selector to manage Pods; a `Service` uses a selector to build endpoints; observability commands use selectors to filter resources.

```yaml
metadata:
  labels:
    app.kubernetes.io/name: order-service
    app.kubernetes.io/instance: production
    app.kubernetes.io/component: backend
    app.kubernetes.io/part-of: commerce
    app.kubernetes.io/version: 1.4.0
```

Each label should represent a meaningful attribute for selection, grouping, or querying. `name` identifies the application, `instance` distinguishes a deployment instance, `component` describes the role, and `version` aids observability. Do not put long strings or continuously changing data into labels just to store information.

Label selectors can use equality-based or set-based conditions:

```text
app.kubernetes.io/name=order-service
environment in (staging, production)
tier notin (batch)
```

The broader a selector is, the greater the risk of selecting unintended resources. A selector `app: backend` can match both `order-service` and `payment-service` if both applications carry that label. Both Service and Deployment selectors must be checked alongside the actual labels on Pods.

## 5. Annotations Are Supplementary Data

Annotations are also key-value pairs in metadata, intended for data not used to identify or select objects. Annotations can store commit hashes, deployment tool metadata, configuration checksums, integration descriptors, audit trails, or directives for a specific controller.

```yaml
metadata:
  annotations:
    example.com/source-revision: "git-8f31c2a"
    example.com/release-owner: "commerce-platform"
    example.com/config-checksum: "sha256:replace-me"
```

Annotations do not produce behavior by themselves. An annotation only has an effect if Kubernetes or a corresponding controller is designed to read it. For example, an ingress controller may read its own annotations; inventing an annotation `restart: true` does not restart a Pod if no controller understands that key.

Do not use annotations for data that needs a selector. A `Service` does not select Pods based on annotations, and a `Deployment` does not use annotations to determine which Pods belong to a `ReplicaSet`. If you need selection, use labels; if you only need notes or options passed to a controller, consider annotations.

## 6. Relationship Between Namespace, Label, and Annotation

| Mechanism | Question answered | Usage example |
| --- | --- | --- |
| Namespace | Which logical scope does the resource belong to? | `orders-prod` and `orders-staging` |
| Label | Which resources are selected or grouped together? | Service selects Pods with `app.kubernetes.io/name` |
| Annotation | What supplementary info or directive is attached? | Build ID, checksum, controller configuration |

One object can use all three mechanisms. Namespace `orders-prod` holds production workloads; labels identify `order-service` Pods; annotations record image revision and `ConfigMap` checksum. Putting each piece of information in its proper place helps controllers and operators reason more accurately.

```mermaid
flowchart TD
    Namespace[orders-prod] --> Deployment[Deployment order-service]
    Deployment --> Pod[Pod]
    Pod --> Label[Labels: name, instance, version]
    Pod --> Annotation[Annotations: revision, checksum]
    Service[Service] -->|label selector| Pod
    Tool[Tool or controller] -->|reads annotation| Pod
```

## 7. Labels in Deployments and Services

The Deployment selector must match labels in the Pod template. The Service selector must also match labels on the Pods that the Service should serve. These two selectors serve different purposes while both relying on labels.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: orders-prod
spec:
  selector:
    app.kubernetes.io/name: order-service
    app.kubernetes.io/instance: production
  ports:
    - name: http
      port: 80
      targetPort: http
```

In this example, the Service only selects Pods carrying both labels. A Pod with `name: order-service` and `instance: staging` will not be selected by the production Service. This is how labels separate deployments without hardcoding Pod IPs.

To diagnose a Service with no endpoints, inspect the Service's namespace, the Service's selector, actual Pod labels, and readiness state. Adding an annotation to a Pod will not fix a selector. Changing labels can remove a Pod from a Service, so changing identifying labels should be treated as a deployment behavior change.

## 8. Labels and Version During Rollouts

A `version` label can aid observability or traffic splitting, though it does not create canary or blue-green deployments on its own. If a Service selector only matches `app.kubernetes.io/name`, both old and new revisions may be selected during a `RollingUpdate`. If the selector also includes `version`, a process must update the Service or corresponding routing resources.

```yaml
labels:
  app.kubernetes.io/name: order-service
  app.kubernetes.io/version: "1.5.0"
```

Do not arbitrarily modify labels required by a Deployment's selector. A Deployment's selector is coupled to its Pod template, and changing the selector may be restricted or break management linkage. When adding labels purely for observability, adding labels outside the selector is usually less risky, though downstream tooling should still be checked.

Checksum annotations are commonly used to change a Pod template when `ConfigMap` or `Secret` contents change. When the checksum is recomputed and written into an annotation on the Pod template, the Deployment sees that the template changed and creates a new revision. Changing an annotation directly on a `ConfigMap` without propagating it into the Pod template does not force a Deployment rollout.

## 9. Namespaces and RBAC

Namespaces scope `Role` and `RoleBinding` objects, while RBAC is the mechanism that grants permissions. For example, `order-service`'s `ServiceAccount` can be granted permission to read specific ConfigMaps in `orders-prod`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: orders-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: orders-prod
subjects:
  - kind: ServiceAccount
    name: order-service
    namespace: orders-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
```

The permission above only allows `get` on the ConfigMap named `order-settings` in the specified namespace. If a discovery component needs to list Services or Pods, that is a separate permission whose scope must be evaluated. Do not grant `cluster-admin` to work around a `403 Forbidden` error for a namespaced operation.

Spring Cloud Kubernetes uses the identity configured for the Pod when accessing the Kubernetes API. Running inside a namespace does not mean the application has permission to read every resource in that namespace. When integrating discovery, `ConfigMap`, `Secret`, or Configuration Watcher, document which component calls the API and which `Role` grants the permissions.

## 10. Annotations in Spring Deployments

Annotations can store pipeline trace metadata:

```yaml
metadata:
  annotations:
    app.example.com/commit: "8f31c2a"
    app.example.com/build-time: "2026-11-24T10:30:00Z"
    app.example.com/config-revision: "orders-v7"
```

These values help correlate running Pods with deployed releases. Do not place Secrets, tokens, or sensitive data in annotations because metadata is often readable by many people and tools. Annotations can also bloat object sizes; large data belongs in appropriate resources or separate storage systems.

If a controller requires specific annotations, use the exact key names, values, and scope supported by that controller. Invalid annotations may be ignored or trigger unexpected behavior. Annotations are not a general configuration mechanism to replace `ConfigMap` or `Secret`.

## 11. Namespaces for Environments and Tenants

Namespaces can separate `orders-dev`, `orders-staging`, and `orders-prod`, though namespaces alone do not satisfy every isolation requirement. Combine quotas, RBAC, `NetworkPolicy`, image policies, admission control, and naming conventions if an environment requires stronger boundaries.

Labels support cross-cutting queries across environments:

```yaml
metadata:
  labels:
    environment: production
    team: commerce
    cost-center: cc-42
```

Do not confuse namespaces and labels. A namespace answers which scope a resource belongs to; a label answers which group or criteria a resource satisfies. One team may own multiple namespaces, and one namespace may contain multiple components, depending on the governance model.

`ResourceQuota` and `LimitRange` are typically applied per namespace. If a Deployment fails to create enough replicas, namespace quota may be the reason even when nodes still have spare capacity. Diagnostics should therefore check namespaces, quotas, events, and permissions.

## 12. Configuration for Spring Applications

A Deployment can set namespace, labels, and annotations in its manifest; `ConfigMap` and `Secret` supply configuration data. Spring Boot reads data injected via environment variables or files. Spring Cloud Kubernetes is only needed when the application must read the Kubernetes API, use discovery, or use an integrated watcher mechanism.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: orders-prod
  labels:
    app.kubernetes.io/name: order-service
  annotations:
    app.example.com/owner: commerce-platform
data:
  spring.profiles.active: production
  orders.max-items: "20"
```

Labels on a `ConfigMap` assist querying and management; annotations hold supplementary information. They do not automatically inject `data` into the application. The Deployment must reference the `ConfigMap`, volume, or appropriate integration mechanism.

If Configuration Watcher tracks ConfigMaps by label or namespace, check the watch scope, the selectors supported by that component, and RBAC permissions. Do not assume every annotation or label is used by the watcher; only behavior configured in the implementation takes effect.

## 13. Troubleshooting Metadata Issues

| Symptom | Check |
| --- | --- |
| `kubectl get` does not show the Deployment | Current namespace and resource name |
| Service has no endpoints | Namespace, selector, Pod labels, and readiness |
| Discovery cannot find service | Searched namespaces, API permissions, labels, or discovery filters |
| `ConfigMap` is not read | Name, namespace, key, mount/env, and RBAC |
| Annotation has no effect | Whether the controller supports that exact annotation |
| Pod ends up in wrong group | Overly broad selector or inconsistent labels |
| Cannot create new Pods | Quota, `LimitRange`, RBAC, scheduler, and events |

Illustrative inspection commands:

```text
kubectl get namespaces
kubectl get deployment -n orders-prod --show-labels
kubectl get pods -n orders-prod --show-labels
kubectl get pods -n orders-prod -l app.kubernetes.io/name=order-service
kubectl describe service order-service -n orders-prod
kubectl get configmap order-settings -n orders-prod -o yaml
kubectl auth can-i get configmap/order-settings --as=system:serviceaccount:orders-prod:order-service -n orders-prod
```

Always specify `-n orders-prod` when diagnosing namespaced resources. A command succeeding in the default namespace does not prove the production workload is configured properly.

## 14. Practical Design Rules

1. Choose namespaces based on administrative and lifecycle boundaries, not merely application names.
2. Use labels for attributes needed for selection, grouping, or querying.
3. Use annotations for audit trails, descriptions, or directives read by supporting controllers.
4. Use organization-owned prefixes for custom labels and annotations to avoid collisions.
5. Keep selectors stable and sufficiently specific.
6. Apply the same core label set across `Deployment`, `Pod`, `Service`, and `ConfigMap` when traceability is needed.
7. Never put Secrets, tokens, or sensitive data into labels or annotations.
8. Verify the namespace of all namespaced resources and `ServiceAccount` permissions.
9. When changing identifying labels, review `Deployment`, `ReplicaSet`, `Service`, `NetworkPolicy`, and observability tooling.
10. Only use annotations that have documentation or a controller actually reading them.

## 15. Self-Check

### Is a namespace an absolute network boundary?

No. A namespace is a logical and administrative boundary. Connectivity between Pods depends on Services, DNS, `NetworkPolicy`, and cluster networking configuration.

### Does a Service use labels or annotations to select Pods?

A Service uses label selectors. Annotations are not used as Service selectors.

### Can labels be used to store long checksums?

Labels are suited for structured data used for selection and grouping. Long checksums or deployment metadata generally belong in annotations; if a checksum must trigger a rollout, place it in an annotation on the Pod template.

### Does changing an annotation on a ConfigMap trigger a Deployment rollout?

Not automatically. A Deployment creates a new revision only when its Pod template changes or another controller triggers a rollout. A common pattern is placing a configuration checksum into a Pod template annotation.

### Does Spring Cloud Kubernetes automatically search all namespaces?

Do not assume that. The scope of discovery or configuration reading depends on implementation, configuration, and RBAC permissions. Explicitly define the namespaces and permissions the integration is allowed to use.

### Why might Pods have matching labels while the Service still has no endpoints?

The Service might be in another namespace, the selector might have an extra unmatched condition, Pods might not pass readiness, ports might not match, or the Service might not use a selector as designed. Inspect the full relationship rather than looking at a single label.

## Conclusion

Namespaces define logical and administrative boundaries; labels provide structured data for selectors to pick resources; annotations store supplementary information for tools and operators. These three mechanisms complement each other and do not replace one another.

When running `SPRING_CLOUD_KUBERNETES` applications on Kubernetes, design namespaces, labels, annotations, and RBAC as one coherent model. Services and Deployments need consistent selectors; `ConfigMap` and `Secret` need the right namespace; Spring Cloud Kubernetes needs clear permissions and read scope. Sound metadata helps controllers work reliably, keeps rollouts observable, and speeds up troubleshooting.
