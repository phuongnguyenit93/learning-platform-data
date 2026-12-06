# Labels, Annotations, and Selectors in Resource Linking

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners explore how Kubernetes orchestrates workloads from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. To deploy, update, monitor, and troubleshoot clusters according to **desired state**, you first need to understand how resources are **tagged with metadata** and **selected into related sets**.

Within the **API and Objects** chapter, this lesson clarifies three frequently confused concepts:

- **Label:** short key/value metadata used to classify, organize, and select resources.
- **Annotation:** supplemental key/value metadata meant for tools or operators; not used as label selector criteria.
- **Selector:** an expression used to **find or select** objects with matching labels.

After this lesson, you will be able to read and design labels/annotations systematically, write syntactically correct selectors, explain how Deployment–ReplicaSet–Pod and Service–Pod relate to each other, and diagnose Service missing-endpoint issues caused by mismatched labels.

## 1. Metadata of a Kubernetes Object

Most Kubernetes resources have `metadata`; two common fields are `metadata.labels` and `metadata.annotations`. Both are maps from string **keys** to string **values**, but their purposes and usage differ.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-demo
  namespace: default
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
    tier: backend
    environment: lab
  annotations:
    example.com/runbook: "https://docs.example.com/runbooks/catalog"
    example.com/change-ticket: "CHG-1024"
spec:
  containers:
    - name: web
      image: nginx:1.27-alpine
```

In the example, `tier=backend` helps query or select Pods by role; `example.com/runbook` helps operators locate support documentation. **An annotation does not automatically grant permissions, establish ownership, or alter application behavior** simply by being declared: only components programmed to read that specific annotation can act on it.

| Criterion | Label | Annotation |
| --- | --- | --- |
| Structure | `metadata.labels`, key/value strings | `metadata.annotations`, key/value strings |
| Purpose | Grouping, selecting objects, label-based orchestration | Recording supplemental metadata for humans and controllers/tools |
| Usable by label selectors? | **Yes** | **No** |
| Value | Short, with syntax/length constraints | More flexible; can hold long text or serialized JSON |
| Example | `app.kubernetes.io/name=catalog`, `tier=backend` | `example.com/runbook`, checksums, build metadata |
| Note | Changing labels can alter membership in Services/NetworkPolicies | Annotations take effect only if a component processes them |

### 1.1. Label Syntax and Limits

A label key typically takes the form:

```text
[DNS_PREFIX/]NAME

app.kubernetes.io/name
team.example.com/cost-center
tier
```

- The `NAME` segment is at most **63 characters** long, must start and end with an alphanumeric character, and may contain letters, digits, hyphens (`-`), underscores (`_`), and dots (`.`) inside.
- `DNS_PREFIX` is optional, structured as a DNS subdomain, up to **253 characters**. Use a domain controlled by your organization to avoid collisions with custom labels.
- A label value is at most **63 characters** long and may be empty; if non-empty, it must satisfy character rules similar to `NAME`.
- The prefixes `kubernetes.io/` and `k8s.io/` are namespaces reserved for Kubernetes components and the surrounding ecosystem; avoid creating custom user labels under these reserved prefixes.

Valid examples: `tier=backend`, `release=v1-2`, `team.example.com/owner=platform`. A full URL or a long JSON string is **not suitable** as a label value; consider an annotation instead.

Labels should generally express **attributes useful for grouping or selection**. Do not stuff application config, secrets, or free-form prose into labels.

### 1.2. How Do Annotations Differ from Labels?

Annotation keys follow naming rules similar to label keys, while values allow more flexible content; total annotation size on an object is capped, typically at **256 KiB**. Annotations do not replace ConfigMaps, Secrets, or long-form documentation repositories.

Common use cases:

- Attaching runbook links, change tickets, build IDs, or config checksums.
- Letting controllers/operators or deployment tools read an annotation key **per a contract defined by that tool**.
- Marking a change on a **Pod template** so a Deployment performs a rollout, such as when using `kubectl rollout restart`.

Do not store access tokens, passwords, private keys, or sensitive data in either labels or annotations: metadata can be listed via the Kubernetes API, monitoring tools, and logs according to access permissions.

## 2. Selectors: Criteria for Choosing Objects from Labels

A selector is a condition applied to object labels. There are two common syntax families: **equality-based** (equal/not equal) and **set-based** (in set, not in set, exists/does not exist).

### 2.1. Equality-Based Selectors

```bash
# Pods with tier=backend
kubectl get pods -l tier=backend

# Same meaning; explicit == syntax
kubectl get pods -l 'tier==backend'

# Select Pods with app=catalog AND tier=backend
kubectl get pods -l 'app=catalog,tier=backend'

# Inequality condition (also includes objects without the tier label)
kubectl get pods -l 'tier!=frontend'

# View object labels
kubectl get pods --show-labels
```

A comma in a selector string represents **AND**: all conditions must match. Kubernetes label selectors **do not have direct OR syntax** across multiple independent conditions like `app=a OR tier=b`.

### 2.2. Set-Based Selectors

```bash
# Accept multiple values for the same label
kubectl get pods -l 'environment in (dev,staging)'

# Exclude listed values; also matches Pods without the environment label
kubectl get pods -l 'environment notin (prod,restricted)'

# Any object that has the key team
kubectl get pods -l 'team'

# Objects WITHOUT the key team
kubectl get pods -l '!team'

# Combine conditions with AND
kubectl get pods -l 'app.kubernetes.io/name in (catalog,orders),tier=backend'
```

**Important distinction:** `tier!=frontend` and `tier notin (frontend)` can also match resources **that lack the `tier` key**. If the intent is "must have `tier`, and `tier` is not `frontend`", combine an existence check with a set exclusion:

```bash
kubectl get pods -l 'tier,tier notin (frontend)'
```

### 2.3. LabelSelector in Manifests

In API resources that have a structured selector field, you may see:

```yaml
selector:
  matchLabels:
    app.kubernetes.io/name: catalog
    tier: backend
  matchExpressions:
    - key: environment
      operator: In
      values:
        - lab
        - staging
    - key: disabled
      operator: DoesNotExist
```

All conditions in `matchLabels` and `matchExpressions` are combined with **AND**. `matchLabels` is equivalent to `key=value` conditions. Operators in the `LabelSelector` structure include `In`, `NotIn`, `Exists`, and `DoesNotExist`; do not confuse them with operators used in node affinity or field selectors.

**Not every selector field uses the same syntax.** For example:

| Location | Typical Selector Type | What Does It Select? |
| --- | --- | --- |
| `kubectl get -l` command | Selector string | List of resources with matching labels |
| `Deployment.spec.selector` | `LabelSelector` (`matchLabels`, `matchExpressions`) | Pods managed by the ReplicaSet/Deployment per controller mechanics |
| `Service.spec.selector` | Equality key/value map | Pods acting as backends for the Service |
| `NetworkPolicy.spec.podSelector` | `LabelSelector` | Pods to which the policy applies within the policy's namespace |
| `NetworkPolicy` peer selector | `podSelector` and/or `namespaceSelector` | Pods/namespaces evaluated as traffic source or destination |
| `Pod.spec.nodeSelector` | Equality key/value map | Nodes with matching labels considered by the scheduler |

**Field selectors** are a separate mechanism, e.g., `kubectl get pods --field-selector spec.nodeName=worker-a`: they filter by API-supported fields, **not label selectors**.

## 3. How Do Labels Connect Deployments, ReplicaSets, and Pods?

A Deployment describes desired state (replica count, Pod template, and rollout strategy). A Deployment manages ReplicaSets; a ReplicaSet manages matching Pods. Controllers use selectors to identify relevant Pods, yet **actual ownership is also represented in Kubernetes via `ownerReferences`**, not solely by labels.

```mermaid
flowchart TD
    D["Deployment catalog-api"] -->|"manages"| RS["Deployment's ReplicaSet"]
    RS -->|"creates and owns"| P1["Pod catalog-api-...-a"]
    RS -->|"creates and owns"| P2["Pod catalog-api-...-b"]
    S["Service catalog-api"] -.->|"selector matches Pod labels"| P1
    S -.->|"selector matches Pod labels"| P2
    NP["NetworkPolicy (if present)"] -.->|"podSelector"| P1
    NP -.->|"podSelector"| P2
```

Dashed arrows from Service/NetworkPolicy represent **label-based selection**, not that the Service or NetworkPolicy owns the Pods.

### 3.1. Example of Deployment and Service Sharing a Label Set

Create a file `labels-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  annotations:
    example.com/runbook: "https://docs.example.com/runbooks/catalog"
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/component: api
        tier: backend
        app.kubernetes.io/version: v1
      annotations:
        example.com/build-id: "build-001"
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  labels:
    app.kubernetes.io/name: catalog
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
```

Read the manifest across three **distinct** locations:

1. `Deployment.metadata.labels` sits on the **Deployment object**; it helps administer/query the Deployment, but **is not automatically applied to Pods**.
2. `Deployment.spec.selector.matchLabels` selects the Pod set; required labels must be declared accordingly in `Deployment.spec.template.metadata.labels`. In `apps/v1`, a Deployment's selector is **immutable after creation**; to change the Pod management model, plan a safe workload creation/replacement.
3. `Deployment.spec.template.metadata.labels` defines labels on **created Pods**. The Service's `spec.selector` finds Pods in the **same namespace** carrying both `app.kubernetes.io/name=catalog` and `app.kubernetes.io/component=api`.

The two labels `tier=backend` and `app.kubernetes.io/version=v1` are present on Pods but **not** in the Service selector. As a result, the Service can continue selecting both `v1` and `v2` Pods as long as those Pods retain the stable application/component labels. This suits normal rollouts; version-based routing may require separate Services, gateways, or traffic rules when intentionally isolating a canary.

### 3.2. What Happens When Labels Are Edited?

| Change | Observable Consequence |
| --- | --- |
| Changing `Deployment.metadata.labels` | Changes only the Deployment object's metadata; no default reason for Pods to receive the new label |
| Changing `Deployment.spec.template.metadata.labels` (still matching selector) | Changes the Pod template, typically triggering a new revision/rollout |
| Changing `Deployment.spec.selector` | Rejected for `apps/v1` Deployments because the selector is immutable |
| Changing a label on a running Pod | The Pod may immediately enter or leave sets selected by a Service or NetworkPolicy; controllers may react per their selector |
| Changing `Service.spec.selector` | The Service can select a different set of backend Pods without creating a new Service |
| Changing `Service.metadata.labels` | Does not automatically alter the backend list; the Service selects Pods via `spec.selector` |

**Do not directly edit controlling labels on controller-owned Pods** as a long-term way to update a Deployment. When a Pod is replaced, labels come from the Pod template again; if changing a label causes a Pod to stop matching its controller's selector, you can also trigger unexpected replacement Pod creation.

### 3.3. Selector and ownerReferences Are Two Distinct Relationships

A selector answers: **"Which objects match these labels?"**. `metadata.ownerReferences` answers: **"Which object owns this resource?"** under the lifecycle/garbage collection model.

Examples:

- A Service selects Pods by label, but **does not own** Pods. Deleting a Service does not make those Pods disappear.
- A Deployment manages ReplicaSets, and ReplicaSets own the Pods they create. Scaling/deleting the Deployment invokes controller rules and garbage collection for dependent objects.
- Some resources link via **explicit names or references**, not selectors: HPA uses `scaleTargetRef`; a Pod references a ConfigMap/Secret by `name`; a Pod uses a PVC via `claimName`.

Do not assume every Kubernetes relationship works as "having the same labels connects them together."

## 4. Service Selecting Pods and Creating EndpointSlices

A `ClusterIP` Service provides a stable access address for a backend group that can change over time. For a Service with `spec.selector`, controllers watch Pods matching the labels and create/update **EndpointSlices** to represent the Service's endpoints.

```mermaid
flowchart LR
    C["Client Pod"] --> DNS["DNS: catalog-api"]
    DNS --> VIP["Service ClusterIP"]
    VIP --> ROUTE["Service routing"]
    ROUTE --> EP["EndpointSlice: eligible Pod IPs"]
    EP --> P1["catalog Pod 1"]
    EP --> P2["catalog Pod 2"]
```

The diagram shows the logical flow: clients usually resolve DNS to the ClusterIP, and cluster networking forwards traffic to an endpoint. **An EndpointSlice is not a data proxy**; it records endpoints for dataplane components to consume.

Important details:

- A Service only selects Pods **within the same namespace** via `spec.selector`.
- A Pod with matching labels is not automatically guaranteed to receive traffic: readiness conditions and endpoint status affect eligibility; exact behavior also depends on Service options such as `publishNotReadyAddresses`.
- A Service **does not need Pods with the same name** as the Service; what matters are the label selector and matching ports/network paths.
- A Service **is not required to have a selector**; in that case, the endpoint set must be managed appropriately, such as via manual EndpointSlices or a dedicated controller.
- If a Service selector is wrong, `kubectl get service` can still show a normal ClusterIP while having **no application endpoints** to forward to.

### 4.1. Practice in a Lab Namespace

The following commands assume a lab cluster, configured `kubectl`, and nodes eligible to run workloads:

```bash
kubectl create namespace labels-lab
kubectl apply -n labels-lab -f labels-demo.yaml

kubectl rollout status deployment/catalog-api -n labels-lab --timeout=120s
kubectl get deployments,pods,services -n labels-lab --show-labels
kubectl get pods -n labels-lab -l 'app.kubernetes.io/name=catalog'
kubectl get pods -n labels-lab -l 'app.kubernetes.io/component=api,tier=backend'

kubectl describe service catalog-api -n labels-lab
kubectl get endpointslices -n labels-lab \
  -l 'kubernetes.io/service-name=catalog-api' -o wide
```

In the output, verify:

1. The Deployment has `2/2` ready replicas after launching successfully.
2. Pods carry labels `app.kubernetes.io/name=catalog` and `app.kubernetes.io/component=api`.
3. The Service has the corresponding selector.
4. The EndpointSlice contains endpoint addresses of eligible Pods; if missing, inspect Pod readiness and selector matching.

### 4.2. Observing a Selector Mismatch in a Controlled Way

Inside the **lab namespace**, edit **only** the `catalog-api` Service using `kubectl edit service catalog-api -n labels-lab` and temporarily change `spec.selector` from:

```yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: api
```

to:

```yaml
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/component: not-found
```

Wait for the controller to sync, then check `kubectl describe service catalog-api -n labels-lab` and EndpointSlices: matching endpoints will drop to 0 if no Pod carries the new value. The Deployment and Pods can remain `Running`: the problem lies in **the backend set the Service selects**, not container health.

Restore the Service from the original manifest:

```bash
kubectl apply -n labels-lab -f labels-demo.yaml
kubectl describe service catalog-api -n labels-lab
kubectl get endpointslices -n labels-lab \
  -l 'kubernetes.io/service-name=catalog-api' -o wide
```

Do not repeat this Service selector experiment in a production namespace because it can disrupt application traffic.

### 4.3. Checking DNS and Service Reachability

If the cluster has CoreDNS and working Pod networking, test from a temporary Pod:

```bash
kubectl run dns-probe -n labels-lab \
  --image=busybox:1.36 --restart=Never \
  --command -- sh -c 'nslookup catalog-api && wget -qO- http://catalog-api'

kubectl logs pod/dns-probe -n labels-lab
kubectl delete pod dns-probe -n labels-lab
```

A test Pod command may exit quickly; inspect logs and Pod status rather than assuming every error message stems from selectors. If endpoints exist yet requests still fail, inspect `targetPort`, readiness, NetworkPolicy, CNI, kube-proxy/dataplane, and the actual application.

### 4.4. Lab Cleanup

```bash
kubectl delete -n labels-lab -f labels-demo.yaml
kubectl delete namespace labels-lab
```

Delete the namespace only if **you created it specifically for this lesson** and no other resources need to be kept. Deleting a namespace removes all namespaced resources inside it.

## 5. Selectors in NetworkPolicy, Scheduling, and Other Systems

Many APIs use labels to decide **which objects a policy applies to**, though labels can express different relationships.

### 5.1. NetworkPolicy: Selecting Pods to Apply Network Rules

Example policy allowing frontend Pods in the **same namespace** to connect via TCP port 80 to backend Pods labeled `app=catalog`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow-frontend
  namespace: labels-lab
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 80
```

**Note:** the Deployment manifest in the previous section uses `app.kubernetes.io/name=catalog`, **not `app=catalog`**. With the current labels, this example policy **selects no backend Pods**. To apply it to the lab, change `NetworkPolicy.spec.podSelector.matchLabels` to:

```yaml
podSelector:
  matchLabels:
    app.kubernetes.io/name: catalog
```

This intentional label mismatch illustrates a real risk: **a policy selecting a different Pod set than you intended**. Test selectors with `kubectl get pods -n labels-lab -l 'app.kubernetes.io/name=catalog'` before deploying policies.

Key principles:

- `NetworkPolicy.spec.podSelector` selects Pods in the **policy's namespace**; `podSelector: {}` selects all Pods in that namespace.
- Inside a single `from`/`to` peer, `podSelector` and `namespaceSelector` **appearing together** mean matching Pods within matching namespaces (AND). Two peers **separated into two list items** mean OR.
- NetworkPolicy takes effect only if the CNI/network implementation supports enforcement. API acceptance of the object does not guarantee traffic is blocked/allowed as expected.
- Once a Pod is selected by a policy for isolation in a given direction, relevant policies contribute to an **additive set of allow rules**; there is no explicit "deny" rule overriding all allows in the basic NetworkPolicy API.

### 5.2. Scheduler Selecting Nodes by Label

In a Pod spec, `nodeSelector` selects **nodes** with matching labels:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
  containers:
    - name: app
      image: nginx:1.27-alpine
```

This is another example of using labels to connect Pod requirements with node capabilities. The scheduler still needs to check allocatable resources, taints/tolerations, topology, volumes, and other constraints; **a matching `nodeSelector` does not guarantee the Pod will be scheduled**.

For complex conditions or soft preferences, use `nodeAffinity` with `requiredDuringSchedulingIgnoredDuringExecution` or `preferredDuringSchedulingIgnoredDuringExecution`. These expressions are declared inside the **Pod spec**, not in `metadata.labels`.

### 5.3. Different Systems Use Labels Differently

- **kubectl:** selects resources to display or operate on by selector; e.g., `kubectl get deployments -l app.kubernetes.io/part-of=commerce`.
- **Monitoring:** may discover/group targets, dashboards, or alerts by label; details depend on the monitoring agent and configuration.
- **GitOps/policy controllers:** may select resources to apply policies or group workloads; check each tool's contract.
- **Topology and Pod affinity:** use Pod/node labels together with topology constraints to decide replica placement.

Do not assume two tools interpret the same label identically, or that every tool-generated annotation/label should be edited by hand.

## 6. Labeling Conventions for Real Environments

Kubernetes recommends a standard set of application labels so tools and humans understand objects consistently. Not all of them are mandatory.

| Recommended Label | Example Meaning | Illustrative Value |
| --- | --- | --- |
| `app.kubernetes.io/name` | Application name | `catalog` |
| `app.kubernetes.io/instance` | A deployment instance | `catalog-prod` |
| `app.kubernetes.io/version` | Application version | `v2` |
| `app.kubernetes.io/component` | Component within the system | `api` |
| `app.kubernetes.io/part-of` | Larger system containing the app | `commerce` |
| `app.kubernetes.io/managed-by` | Management tool | `Helm` |

Recommendations for multi-service systems:

1. **Design labels for clear purposes.** For instance, `name` to group Pods of the same application, `component` to distinguish API/worker, and `part-of` to locate an entire product.
2. **Keep control selector labels stable.** Put frequently changing attributes like version/build in additional labels if changes should not drop endpoints or alter the Pod set owned by a controller.
3. **Use namespaces for scope partitioning**, together with RBAC/NetworkPolicy and actual enforcement mechanisms; labels are **not a security boundary**.
4. **Choose clear governance prefixes** for custom labels/annotations, such as `platform.example.com/team`, and document policy on who can change them.
5. **Avoid uncontrolled value cardinality** on labels used for metrics/cost attribution; high-cardinality labels can strain monitoring or management systems.
6. **Do not rely on metadata to hold secrets.** Use Secrets, access controls, encryption, and protection appropriate for the data.

### Do Annotations Automatically Trigger Application Rollouts?

No. Distinguish between:

```yaml
# Case A: annotation on the Deployment object itself
metadata:
  annotations:
    example.com/change-ticket: "CHG-1024"

# Case B: annotation inside the Deployment's Pod template
spec:
  template:
    metadata:
      annotations:
        example.com/config-revision: "sha256-abc..."
```

A change inside the **Pod template** alters `PodTemplateSpec`, so the Deployment can create a new ReplicaSet/revision and roll out Pods. Changing an annotation **only on `Deployment.metadata`** does not modify the Pod template. `kubectl rollout restart deployment/catalog-api` works by updating an annotation on the template to trigger a rollout.

Similarly, adding a checksum annotation does not automatically compute checksums or watch ConfigMaps: a pipeline, Helm chart, or controller must **update the annotation value** when config content changes.

## 7. Checklist When Resources Do Not "Link" as Expected

When a Deployment has Pods but the Service receives no traffic, or a policy does not apply, investigate in order:

1. **Identify selected objects and scope.** Which namespace does the Service select Pods in? Which Pods does the NetworkPolicy select? Which keys does the Deployment selector use?
2. **Read the actual selectors**, do not rely on object names:

   ```bash
   kubectl get deployment catalog-api -n labels-lab -o yaml
   kubectl get service catalog-api -n labels-lab -o yaml
   kubectl describe service catalog-api -n labels-lab
   ```

3. **Cross-check Pod labels and selectors using matching filter commands:**

   ```bash
   kubectl get pods -n labels-lab --show-labels
   kubectl get pods -n labels-lab \
     -l 'app.kubernetes.io/name=catalog,app.kubernetes.io/component=api' \
     -o wide
   ```

4. **Check endpoints and readiness:**

   ```bash
   kubectl get endpointslices -n labels-lab \
     -l 'kubernetes.io/service-name=catalog-api' -o yaml
   kubectl get pods -n labels-lab -o wide
   kubectl describe pod -n labels-lab POD_NAME
   ```

5. **Distinguish selection errors from dataplane errors.** If the Service has no endpoints, prioritize checking labels, namespace, and readiness. If endpoints are accurate yet requests still fail, inspect Service `port`/`targetPort`, what the app listens on, DNS/CNI/NetworkPolicy, or other traffic policies.
6. **Fix the source of desired state.** For Deployment-managed Pods, update the Deployment/Helm/GitOps manifest rather than repeatedly hand-editing Pod labels; monitor the rollout and confirm endpoints recover.

| Symptom | Possible Label/Selector Relation | How to Verify |
| --- | --- | --- |
| Service has ClusterIP but no endpoints | `spec.selector` does not match Pod labels or Pods are not Ready | Compare `kubectl describe svc`, `kubectl get pods --show-labels`, EndpointSlice |
| Deployment rejects selector update | `apps/v1` selector is immutable | Check validation/API error; plan a new workload if a change is needed |
| Pods of multiple versions all receive traffic | Service selector omits the `version` label | Check `Service.spec.selector` and Pod labels |
| NetworkPolicy does not block traffic | Selector misses Pods or CNI does not enforce | Check `podSelector`/namespace, test policy and CNI capabilities |
| Pod won't schedule onto node despite free resources | `nodeSelector`/affinity does not match node labels | `kubectl describe pod` and `kubectl get nodes --show-labels` |
| `kubectl -l` returns too few or too many objects | AND conditions, `!=`/`notin` operators, missing key | Split selector into single conditions and compare against actual labels |
| Changed annotation but Pods didn't restart | Only modified Deployment metadata | Check whether the change resides inside `spec.template` |

## 8. Self-Check Questions

1. Why does adding `metadata.labels` on a Deployment not mean new Pods receive that label?
2. If a Service selects `app=catalog,tier=backend`, will a Pod with only `app=catalog` be selected? Why?
3. Why can the selector `tier!=frontend` return results different from the intent "only select Pods tagged with `tier`"?
4. How does changing `Service.spec.selector` differ from changing `Deployment.spec.selector`?
5. When a Service has no endpoints, why should you check both **labels and readiness** instead of only running `kubectl get pods`?
6. Does an annotation holding a config checksum update automatically when the ConfigMap changes? What component must alter the Pod template to trigger a rollout?
7. How do label selectors and `ownerReferences` differ? Does deleting a Service automatically delete the Pods it selects?

Answer hints: (1) Pod labels live in `spec.template.metadata.labels`; (2) no, because the `tier=backend` condition is missing; (3) inequality conditions can match objects lacking the key; (4) a Service selector can be changed to select backends, whereas an `apps/v1` Deployment selector is immutable; (5) endpoints also depend on readiness; (6) no, a tool/controller must update the template; (7) selectors choose members while owner references express ownership/lifecycle—a Service does not own Pods.

## Summary

**Labels describe resources; selectors choose resources by label; annotations add supplemental information for humans or tools that know how to use them.** This trio allows controllers and Kubernetes components to work with continuously changing sets of objects, though each API has **its own scope and selector interpretation**.

In operations, always verify three things: **where the selector lives, which object's labels it selects, and whether the matching objects are actually ready**. For Deployments, distinguish Pod-managing selectors from `ownerReferences`; for Services, inspect Pod labels/EndpointSlices; for NetworkPolicies, verify selected Pods and CNI enforcement. Stable labeling conventions and manifest-driven changes make rollouts, monitoring, and cluster workload troubleshooting safer.
