# Designing Labels for Application, Version, Environment, and Owner

## Lesson Objectives

A Kubernetes cluster can contain hundreds of Deployments, Services, Pods, Jobs, ConfigMaps, and Secrets. Relying solely on resource names makes it hard to answer: "Which Pods belong to the orders app?", "Which release is running in staging?", "Which team is responsible?", or "Which Pods should this Service route traffic to?" **Labels** provide a structured way to attach metadata for finding, grouping, and selecting resources based on stable criteria.

After this lesson, you will be able to:

- Explain what labels are, where they live under `metadata`, and how they differ from resource names, namespaces, and annotations.
- Design a consistent label set for **application**, **instance**, **component**, **version**, **environment**, and **owner team**.
- Apply standard `app.kubernetes.io/*` labels alongside custom keys using an organizational DNS prefix.
- Choose **stable** labels for Deployment/ReplicaSet/Service selectors and use **mutable/varying** labels for queries, observability, and reporting.
- Write manifests for Namespaces, Deployments, and Services; filter with `kubectl` using equality-based and set-based selectors.
- Understand the impact of modifying labels on rollouts, Service endpoints, network policies, and governance systems.
- Deploy and observe an example on a lab cluster; diagnose mismatched selectors, non-inherited metadata, or incorrect version labels.
- Apply labels when deploying, updating, monitoring, and controlling Kubernetes workloads according to desired state.

**Prerequisites:** familiarity with Pods, Deployments, Services, and basic YAML syntax. This lesson belongs to the *Namespace and Metadata* chapter of the Kubernetes orchestration module, connecting to networking, scheduling, RBAC, autoscaling, and safe operations. Mutating commands in the hands-on section are strictly for a dedicated lab cluster.

## 1. From Operational Questions to a Consistent Label System

Suppose an e-commerce platform team maintains `catalog-api`, `orders-api`, and `checkout-worker`. Each application may have multiple instances, `dev`/`staging`/`prod` environments, and rolling-out versions. Looking only at a Pod name like `orders-api-746cd9f5c6-q2jmx`, it is hard to tell which version a Pod runs or which team operates it.

A label set for an `orders-api` Pod might look like:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: commerce-platform
    app.kubernetes.io/version: "2.4.1"
    app.kubernetes.io/managed-by: helm
    example.com/environment: prod
    example.com/owner-team: commerce-backend
```

**This is an illustrative metadata snippet**, not a complete manifest. The `example.com` prefix is an example domain; in real projects, use a DNS domain managed by your organization or an agreed-upon prefix that avoids colliding with other systems.

With this structure, you can answer:

| Question | Label to Inspect |
|---|---|
| Which application does the Pod belong to? | `app.kubernetes.io/name` |
| How do two installations of the same app differ? | `app.kubernetes.io/instance` |
| Is the Pod an API, worker, or frontend? | `app.kubernetes.io/component` |
| Which larger system do these apps belong to? | `app.kubernetes.io/part-of` |
| Which version does this Pod run? | `app.kubernetes.io/version` |
| Which tool/process manages this resource? | `app.kubernetes.io/managed-by` |
| Is this resource in dev, staging, or production? | `example.com/environment` |
| Which team is responsible? | `example.com/owner-team` |

However, **not every label should be used to select Service backends or identify a Deployment's Pods**. Version and owner team can change. A good design classifies labels by purpose before using them in selectors.

## 2. What Is a Label in Kubernetes?

A label is a **string key–value pair** placed in `metadata.labels` of a Kubernetes object. An object can have multiple labels; Kubernetes and integrated systems use labels to organize, search, and, in many APIs, **select a set of objects** to act upon.

Example Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-web
  namespace: example-lab
  labels:
    app.kubernetes.io/name: demo-web
    app.kubernetes.io/component: frontend
    example.com/environment: lab
spec:
  containers:
    - name: nginx
      image: nginx:1.28.0-alpine
```

This manifest only illustrates where `metadata.labels` goes. Namespace `example-lab` must exist before creating the Pod. When using a controller like Deployment, declare labels in the **Pod template** so newly created Pods receive them.

### 2.1. Namespaces and Labels Solve Different Problems

- **Namespace** divides the object naming scope and serves as a basis for certain permission/policy/resource mechanisms. For example, `orders-api` can exist in both `staging` and `production` namespaces without name collisions.
- **Label** describes and groups objects across multiple dimensions within a namespace or across namespaces you are permitted to view.
- **Selector** is a condition used to find or link resources by labels; for example, a Service selects Pods using a label set.

A label like `example.com/environment: prod` **does not move** a Pod into the production namespace and does not grant/alter RBAC permissions. A Namespace also **does not automatically propagate** all of its labels down to Deployments/Pods inside it.

### 2.2. Labels Differ from Names and UIDs

| Attribute | Primary Role | Key Point to Remember |
|---|---|---|
| `metadata.name` | Resource name within its scope (namespace or cluster) | Used to address one exact object |
| `metadata.namespace` | Namespace containing a namespaced object | Not a label or an absolute security boundary |
| `metadata.uid` | Unique identifier for one lifetime of an object | A deleted/recreated Pod gets a new UID even if its name is reused |
| `metadata.labels` | Classifying, querying, and selecting objects | Mutable if API/policies allow |
| `metadata.annotations` | Descriptive or configuration metadata not used by label selectors | Can hold longer text; still must not store secrets |

**Do not use labels as a substitute for a Pod's unique identifier.** Two Pods of the same application and version usually share identical labels: that is precisely how a Service or controller manages them as a group.

## 3. Label Syntax Rules and Constraints to Remember

A label takes the form:

```text
<optional-DNS-prefix>/<key-name>: <value>
```

Example:

```yaml
labels:
  app.kubernetes.io/name: orders-api
  example.com/owner-team: commerce-backend
  example.com/environment: staging
  cost-center: "42"
```

The part before the slash is the **prefix**, usually an organizational DNS subdomain; the part after is the key **name**. Keys without a prefix are also supported by Kubernetes, but a custom prefix should be used for system/organizational conventions to reduce collisions.

| Part | Main Rules | Valid Examples |
|---|---|---|
| Prefix (optional) | Valid DNS subdomain, max 253 chars; lowercase per DNS rules, sublabels separated by dots | `app.kubernetes.io`, `example.com` |
| Key name | Max 63 chars; starts/ends with alphanumeric; `-`, `_`, `.` allowed inside | `name`, `owner-team`, `build.version` |
| Value | String up to 63 chars; may be empty; if non-empty, must start/end with alphanumeric, `-`, `_`, `.` allowed inside | `prod`, `orders-api`, `v2.4.1`, `42` |

Label values are **case-sensitive** and must match valid character patterns. Kubernetes labels do not support YAML boolean or numeric types; represent them as strings. For values that look like numbers or versions, **quote them** so the YAML parser does not infer another data type:

```yaml
labels:
  app.kubernetes.io/version: "2.4.1"
  example.com/cost-center: "42"
  example.com/compliance-reviewed: "true"
```

Invalid or unsuitable examples:

| Unsuitable Label | Why? | How to Fix |
|---|---|---|
| `example.com/owner: team A` | Value contains a space | `example.com/owner: team-a` |
| `app.kubernetes.io/version: "2.4.1+build.8"` | `+` is invalid in label values | Use `"2.4.1"` in label, full build info in annotation |
| `example.com/git-commit: "<a 64-char SHA>"` | Exceeds 63 characters if kept at 64 chars | Use a controlled short commit or store full SHA in annotation |
| `example.com/owner-email: team@example.com` | `@` is invalid; personal emails are also unsuitable | Use team slug in label, contact in governance system |
| `kubernetes.io/my-company-flag: on` | `kubernetes.io` prefix is reserved for Kubernetes | Choose an organization-owned prefix |

Kubernetes reserves the `kubernetes.io/` and `k8s.io/` prefixes for system components. The recommended `app.kubernetes.io/*` label set is a **separately published standard convention** for identifying applications and may be used as defined.

### 3.1. Why Not Put Arbitrary Data into Labels?

Labels should be **short values from a managed set that are useful for grouping/selection**. Avoid tokens, passwords, URLs with sensitive parameters, large JSON payloads, personal emails, or per-request labels. Labels appear across many APIs, monitoring tools, and logs; they are **not a secret store**.

Metrics systems may turn certain labels into metric dimensions. Using unique, constantly changing IDs such as request IDs, timestamps, or full commit hashes on every Pod can cause a huge spike in metric combinations (*high cardinality*), degrading storage and query performance. Only use version/build labels when they genuinely serve release management and their value count is controlled.

## 4. Recommended Label Set for Applications

Kubernetes publishes common labels under the `app.kubernetes.io/` prefix. This is a **convention standardizing expression**, not something Kubernetes auto-populates on every object.

| Recommended Label | Meaning | Example | Stability |
|---|---|---|---|
| `app.kubernetes.io/name` | Primary application/software name | `orders-api` | Usually stable |
| `app.kubernetes.io/instance` | Unique name identifying an application installation/instance | `orders-prod` | Usually stable over the instance lifecycle |
| `app.kubernetes.io/component` | Architectural role of the component | `api`, `worker`, `frontend` | Usually stable |
| `app.kubernetes.io/part-of` | Larger system/product this component belongs to | `commerce-platform` | Relatively stable |
| `app.kubernetes.io/version` | Version of the application or component | `"2.4.1"` | **Changes on release** |
| `app.kubernetes.io/managed-by` | Tool managing the application | `Helm` or `kustomize` | Changes if management method changes |

Note: casing in **values** is decided by your organization; a common value for `managed-by` is `Helm`. Standardize on one casing rather than mixing `Helm`/`helm`/`HELM` if reporting relies on exact matching.

### 4.1. Distinguishing `name`, `instance`, and `part-of`

Suppose the same `orders-api` application is deployed as two independent instances:

```text
Product: commerce-platform
  ├── Application: orders-api
  │   ├── Instance: orders-staging
  │   └── Instance: orders-prod
  └── Application: checkout-worker
      └── Instance: checkout-prod
```

- `name` identifies the **application**.
- `instance` distinguishes a **specific deployment**, such as a Helm release or per-tenant/per-environment instance.
- `part-of` links applications into a **larger system**.
- `component` separates workload roles within the same application if needed.

Not every resource needs all six labels; choose a minimal set that management tools actually consume, then add consistently as needed.

### 4.2. Suggested Standard for the Practice Module

In a multi-team environment, you might adopt an internal standard:

```yaml
labels:
  app.kubernetes.io/name: orders-api
  app.kubernetes.io/instance: orders-staging
  app.kubernetes.io/component: api
  app.kubernetes.io/part-of: commerce-platform
  app.kubernetes.io/version: "2.4.1"
  app.kubernetes.io/managed-by: Helm
  example.com/environment: staging
  example.com/owner-team: commerce-backend
```

**The `managed-by` value must reflect how the app is actually operated.** If a workload is managed by a Helm chart, the chart usually sets this label. If you are applying YAML manifests manually, do not set `managed-by: Helm` just to match an example: that creates misleading information and can confuse audit tools.

## 5. Designing Environment and Owner Labels

Kubernetes does not mandate a single official key across all clusters for `environment` or `owner`. An organization can choose **custom labels with its own prefix** and document the standard across platform, DevOps, security, and FinOps teams.

A simple policy:

| Attribute | Suggested Key | Allowed Values | Purpose |
|---|---|---|---|
| Environment | `example.com/environment` | `dev`, `staging`, `prod`, `lab` | Environment reporting, filtering workloads |
| Owner team | `example.com/owner-team` | `commerce-backend`, `platform`, `data` | Routing responsibility, operational reporting |
| Cost center (if needed) | `example.com/cost-center` | Controlled slug/code | Cost allocation, inventory reconciliation |
| Governance tier (if needed) | `example.com/tier` | `critical`, `standard`, `experimental` | Policy and dashboard support; does not replace SLAs |

**Constrain values to an agreed catalog**, for instance a team only has the slug `commerce-backend` rather than sometimes `commerce` and sometimes `commerce_backend`. A typo in a label rarely causes an API error, but makes resources vanish from filtered queries or get misclassified.

### 5.1. Separating Environments by Namespace or Label?

Normally you should **separate environments using namespaces, clusters, or both** according to security/operational requirements; environment labels serve as a metadata layer for organization and querying.

Example:

```text
Cluster staging
  namespace orders-staging
    labels: example.com/environment=staging
    Deployment/Pod:
      example.com/environment=staging

Cluster production
  namespace orders-prod
    labels: example.com/environment=prod
    Deployment/Pod:
      example.com/environment=prod
```

Similarly, a lab cluster might hold multiple namespaces, each labeled `environment=lab`. **Environment labels do not replace authorization boundaries**: a Pod carrying `environment=prod` inside a dev namespace is not moved to production or protected by production policies.

### 5.2. Do Labels on a Namespace Automatically Appear on Pods?

**No.** If a Namespace has:

```yaml
metadata:
  name: orders-staging
  labels:
    example.com/environment: staging
    example.com/owner-team: commerce-backend
```

Pods inside that namespace **do not automatically inherit** those two labels. If dashboards, Service selectors, or policies select Pods by label, ensure those labels are declared in `Pod.metadata.labels` or `Deployment.spec.template.metadata.labels`.

An organization-installed admission controller might inject labels automatically by rule, but that is **additional cluster policy**, not default behavior in every Kubernetes cluster.

### 5.3. Owner Labels Are Not Login Accounts

`example.com/owner-team: commerce-backend` shows which team handles incidents or change requests. It does **not**:

- Grant `kubectl apply` permissions to team members.
- Define the `ServiceAccount` used by Pods.
- Replace `RoleBinding`, `ClusterRoleBinding`, or RBAC policies.
- Provide a secure private contact address.

Actual permissions depend on RBAC and the identity system. If an owner directory is needed, use an inventory system or an annotation containing a non-sensitive reference rather than placing personal emails in labels.

## 6. Most Important: Query Labels vs. Selection Labels

Labels have two common usage patterns:

1. **Inventory/observability labels:** help humans or tools query, classify, observe, and report.
2. **Selection labels:** used by controllers or objects such as Deployments/Services to **decide which objects belong to a managed set or receive traffic**.

The two patterns can share some keys, but selection labels must be especially stable.

### 6.1. Deployment Selector Must Match Pod Template

Consider:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
      app.kubernetes.io/instance: orders-staging
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
        app.kubernetes.io/instance: orders-staging
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "2.4.1"
        example.com/environment: staging
        example.com/owner-team: commerce-backend
    spec:
      containers:
        - name: api
          image: example.invalid/orders-api:2.4.1
```

The `example.invalid` image is illustrative only and cannot actually run. Points to observe:

- `spec.selector.matchLabels` uses three **stable** values to identify the Pod set.
- `template.metadata.labels` contains **at least the labels required to match the selector**, plus additional labels.
- `app.kubernetes.io/version` and `example.com/owner-team` are on the Pod template **but not in the selector**.

For `apps/v1` Deployments, `spec.selector` is a critical field and **cannot be edited like a normal field after the Deployment is created**. Design selectors carefully from the start; fixing a bad selector may require replacing the resource via a controlled migration plan.

### 6.2. Why Not Put Version in the Deployment Selector?

If the selector were:

```yaml
selector:
  matchLabels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/version: "2.4.1"
```

then when updating the Pod template to `"2.4.2"`, the selector would no longer match the template. The API would reject the new configuration or hit immutability constraints on the selector; the design itself also does not work with rolling updates.

**Version changes per release; the selector identifying a workload must endure across releases.**

Similarly, avoid volatile attributes such as:

- Creation timestamp or deployment date.
- Commit hash/build ID.
- Owner team that may be handed over.
- Environment if represented at another layer or subject to change during migrations.

While `environment` sometimes stays constant over a Deployment's life, putting it in the selector can still complicate environment migrations/convention changes. For most application Deployments, `name + instance + component` is an easy-to-maintain choice.

### 6.3. Service Selector Should Select All Matching Replicas

A Service can be defined as:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-staging
    app.kubernetes.io/component: api
  ports:
    - port: 80
      targetPort: 8080
```

This example Service omits namespace; the API uses the target namespace of the creation request. Service applies an **AND** condition across key–value pairs in `spec.selector`. Only Pods matching the entire label set are selected as backends.

Services normally route to ready endpoints from Pods; having matching labels is **not sufficient** if readiness probes have not passed. EndpointSlices reflect the corresponding backends; a matching selector does not always mean endpoints are ready.

### 6.4. Diagram of Deployment – Pod – Service Relationships

```mermaid
flowchart TB
    D["Deployment orders-api<br/>selector: name + instance + component"] --> RS["ReplicaSet"]
    RS --> PA["Pod A<br/>version 2.4.1<br/>Ready"]
    RS --> PB["Pod B<br/>version 2.4.1<br/>Ready"]
    RS --> PC["Pod C<br/>version 2.4.2<br/>Starting"]
    S["Service orders-api<br/>selector: name + instance + component"] -. "Selects by label" .-> PA
    S -. "Selects by label" .-> PB
    S -. "Selects by label" .-> PC
    CLIENT["Client"] --> S
    PA -. "Endpoint Ready" .-> READY["Ready endpoint set"]
    PB -. "Endpoint Ready" .-> READY
    PC -. "Not Ready yet" .-> WAIT["Not receiving normal traffic yet"]
```

The diagram illustrates **one stage of a rolling update**; in reality, a Deployment may be managing two ReplicaSets, each with a different Pod template. The Service selector stays constant across releases so callers do not need to change their logical address when a new version rolls out.

### 6.5. Not All Selectors Share the Same Syntax

- **Deployment/ReplicaSet** uses `spec.selector.matchLabels` and/or `matchExpressions` (a `LabelSelector` object).
- **Service `spec.selector`** is an equality key–value map; it does not accept `matchExpressions` in this structure.
- **NetworkPolicy `podSelector`/`namespaceSelector`** supports `LabelSelector` expressions to select sets of Pods or namespaces.
- **Node affinity/Pod affinity** has its own selector structure and semantics; not every API accepts the raw `kubectl -l` string format.

Always check the object's schema. If you want a Service to select both versions simultaneously during a rollout, **do not put version in the Service selector**; keep stable identity labels.

## 7. Label Selectors: How Kubernetes Filters Objects

With `kubectl`, `-l` or `--selector` filters objects by labels. A selector can be equality-based or set-based.

### 7.1. Equality-Based Selectors

```bash
# Single condition
kubectl get pods -l 'app.kubernetes.io/name=orders-api'

# Two AND conditions, separated by a comma
kubectl get pods -l 'app.kubernetes.io/name=orders-api,example.com/environment=staging'

# Inequality condition (includes objects missing the key per selector semantics)
kubectl get pods -l 'example.com/environment!=prod'
```

Depending on the environment, an inequality condition can also match objects **that do not have that label at all**. If you want to ensure the label exists, combine it with a presence check.

### 7.2. Set-Based Selectors

```bash
# Value in a given set
kubectl get pods -l 'example.com/environment in (dev,staging)'

# Value not in set
kubectl get pods -l 'example.com/environment notin (prod)'

# Has the owner-team label, regardless of value
kubectl get pods -l 'example.com/owner-team'

# Does not have the owner-team label
kubectl get pods -l '!example.com/owner-team'
```

These examples use single quotes to prevent the shell from interpreting `!` or parentheses. Different operating systems/shells have different quoting rules; check the proper syntax when using PowerShell or cmd.

### 7.3. Selectors Are AND; No General OR Across Multiple Keys

For example:

```text
app.kubernetes.io/name=orders-api,example.com/environment=prod
```

means matching application `orders-api` **and** environment `prod` **at the same time**. Selectors do not express a general OR across two different keys in the shorthand `kubectl -l` syntax. `in (x,y)` expresses multiple values **for the same key**.

### 7.4. Common `kubectl` Commands for Inspecting Labels

```bash
# Show all labels of Pods in a namespace
kubectl -n orders-staging get pods --show-labels

# Display specific labels as columns for comparison
kubectl -n orders-staging get pods \
  -L app.kubernetes.io/name,app.kubernetes.io/version,example.com/owner-team

# Select the exact Pod group for an application and instance
kubectl -n orders-staging get pods \
  -l 'app.kubernetes.io/name=orders-api,app.kubernetes.io/instance=orders-staging'

# Inspect namespaces in the staging environment
kubectl get namespaces -l 'example.com/environment=staging'
```

These read commands may return `Forbidden` if your identity lacks permissions. Use `kubectl auth can-i list pods -n orders-staging` to separate authorization errors from selector issues. When mutating/reading on real clusters, always pass `--context <verified-context>` or use a governed kubeconfig.

## 8. Labels vs. Annotations: Use the Right Metadata Type

Kubernetes provides two common metadata mechanisms:

| Criterion | Label | Annotation |
|---|---|---|
| Purpose | Grouping, querying, selectors, observability, policies | Supplemental info, integration config, references |
| Structure | Short key–value pairs following label syntax rules | String key–value pairs; values are more flexible and longer |
| Usable in label selectors? | **Yes** | **No** |
| Suitable for long data? | No | More suitable, though still size-limited |
| Safe for storing secrets? | No | **No** |

Combined example:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/instance: orders-prod
    app.kubernetes.io/version: "2.4.1"
    example.com/owner-team: commerce-backend
  annotations:
    example.com/source-revision: "a32b71e091b9f279fd3a1230c0ffee0012345678"
    example.com/runbook-url: "https://docs.example.invalid/runbooks/orders-api"
    example.com/release-note: "Deploy includes timeout fix for payment endpoint"
```

The URL and revision above are dummy data. The `version` label serves querying/grouping; the `source-revision` annotation identifies the exact commit used to build the image if updated accurately by the pipeline. Never put raw JWTs, tokens, connection strings, passwords, or PII into either metadata field.

**Note:** total annotation size is limited (typically documented by Kubernetes as max 256 KiB per object). Annotations are metadata, not a place to store large logs/binaries or full historical records.

### 8.1. Version Label Differs from Image Tag

An image can be referenced by tag or digest:

```yaml
containers:
  - name: api
    image: registry.example.invalid/orders-api:2.4.1
```

The `app.kubernetes.io/version: "2.4.1"` label is **information declared by a human or tool**. Kubernetes does not enforce that it equals the image tag, and does not automatically update the label when the image is changed via `kubectl set image`. To verify what image a container actually runs, check `spec.containers[].image` along with `status.containerStatuses[].imageID` and trusted provenance data.

For versions with complex metadata (e.g., SemVer with plus signs or long commit SHAs), put a valid version label and store the full build revision in an annotation or release system.

## 9. Complete Manifest Structure: Namespace, Deployment, and Service

We will design an example running **NGINX** as a sample web application. The goal is to clarify the **four label categories: application, version, environment, and owner**, and how selectors match Pods. This is a simple stateless workload for learning, not a production system.

### 9.1. Standardizing the Label Set for the Lab

| Meaning | Key | Lab Value | Used in Selector? |
|---|---|---|---|
| Application | `app.kubernetes.io/name` | `nginx-demo` | **Yes** |
| Instance | `app.kubernetes.io/instance` | `sample-shop-lab` | **Yes** |
| Component | `app.kubernetes.io/component` | `frontend` | **Yes** |
| System | `app.kubernetes.io/part-of` | `sample-shop` | Grouping only |
| App/demo version | `app.kubernetes.io/version` | `"1.28.0"` | **No** |
| Management tool | `app.kubernetes.io/managed-by` | `manifests` | No |
| Environment | `example.com/environment` | `lab` | Not in this example |
| Owner | `example.com/owner-team` | `platform-learning` | No |

For a demo built on the NGINX image, the version label uses the chosen NGINX version for learning. For real applications, this label should represent the **application version released by the delivery team**, not necessarily a reverse proxy or sidecar version.

### 9.2. `namespace.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: labels-lab
  labels:
    example.com/environment: lab
    example.com/owner-team: platform-learning
    app.kubernetes.io/part-of: sample-shop
```

**Note:** the namespace has its own labels, which are not automatically propagated to Pods. We will declare Pod labels explicitly in the Pod template.

### 9.3. `workload.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-demo
  namespace: labels-lab
  labels:
    app.kubernetes.io/name: nginx-demo
    app.kubernetes.io/instance: sample-shop-lab
    app.kubernetes.io/component: frontend
    app.kubernetes.io/part-of: sample-shop
    app.kubernetes.io/version: "1.28.0"
    app.kubernetes.io/managed-by: manifests
    example.com/environment: lab
    example.com/owner-team: platform-learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: nginx-demo
      app.kubernetes.io/instance: sample-shop-lab
      app.kubernetes.io/component: frontend
  template:
    metadata:
      labels:
        app.kubernetes.io/name: nginx-demo
        app.kubernetes.io/instance: sample-shop-lab
        app.kubernetes.io/component: frontend
        app.kubernetes.io/part-of: sample-shop
        app.kubernetes.io/version: "1.28.0"
        app.kubernetes.io/managed-by: manifests
        example.com/environment: lab
        example.com/owner-team: platform-learning
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: nginx-demo
  namespace: labels-lab
  labels:
    app.kubernetes.io/name: nginx-demo
    app.kubernetes.io/instance: sample-shop-lab
    app.kubernetes.io/component: frontend
    app.kubernetes.io/part-of: sample-shop
    app.kubernetes.io/managed-by: manifests
    example.com/environment: lab
    example.com/owner-team: platform-learning
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: nginx-demo
    app.kubernetes.io/instance: sample-shop-lab
    app.kubernetes.io/component: frontend
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Reading the manifest across three areas:**

1. `Deployment.metadata.labels` classifies **the Deployment object itself** when querying. These labels are **not automatically copied** down to Pods.
2. `Deployment.spec.template.metadata.labels` provides the labels for **every new Pod created by the Deployment/ReplicaSet**; therefore it must include the keys required by selectors.
3. `Service.spec.selector` selects Pods using the stable label set, excluding version, environment, or owner. `Service.metadata.labels` is for managing the **Service object**, not backend selection criteria.

**Why does the Service not have a version label?** The `nginx-demo` Service stays stable and points to the workload across many updates. Putting a fixed version in Service metadata can mislead observers during a rolling update when Pods of two versions exist simultaneously.

### 9.4. Why Does a Version Label in the Pod Template Trigger a Rollout?

In a Deployment, `spec.template` is the **Pod template**. When you update a label in `spec.template.metadata.labels`, the Pod template changes; the Deployment controller can create a new ReplicaSet and perform a rollout even if the image has not changed.

Therefore, for a new application version, update **both the image and the version label in the Pod template** as a single reviewed change. If you only edit the outer `Deployment.metadata.labels`, existing and new Pods will not automatically receive the desired version label.

Editing labels directly on **Deployment-managed Pods** is usually unsustainable: the controller may recreate Pods from the old template, or removing an identifying label can cause the Pod to stop matching the Service/ReplicaSet selector.

## 10. Hands-On on a Lab Cluster: Create, Query, and Verify Selectors

### 10.1. Prepare and Confirm the Target Cluster

You need `kubectl` and a lab cluster with Nodes having sufficient resources and permissions to create Namespaces, Deployments, Services, and Pods. For example, you can use `kind` with Docker/a suitable container engine; all following commands use the `kind-label-design-lab` context to avoid relying on `current-context`.

Only create a local cluster if you own that environment and no cluster with the same name exists:

```bash
# The first commands only read tool state
kubectl version --client
kind version
kind get clusters

# Run only when no "label-design-lab" cluster is already used by someone else
kind create cluster --name label-design-lab

# Verify the exact target
kubectl --context kind-label-design-lab cluster-info
kubectl --context kind-label-design-lab get nodes -o wide
kubectl config get-contexts
```

If you already have a dedicated lab cluster, you can use that lab context and adjust **all** commands accordingly. Never run cluster or Namespace creation/deletion on production just to practice labels.

### 10.2. Create the Namespace First, Then Validate the Workload

Save `namespace.yaml` and `workload.yaml` from the previous sections. Separating Namespace creation and workload manifests makes server-side validation clearer:

```bash
# Check whether the Namespace already exists on the right cluster
kubectl --context kind-label-design-lab get namespace labels-lab

# Build the object client-side before persisting
kubectl --context kind-label-design-lab \
  apply --dry-run=client -f namespace.yaml -o yaml

# Create the lab Namespace
kubectl --context kind-label-design-lab apply -f namespace.yaml

# Now that the Namespace exists, run server-side dry-run on the workload
kubectl --context kind-label-design-lab -n labels-lab \
  apply --dry-run=server -f workload.yaml -o yaml

# Preview diffs before writing (exit code 1 usually indicates a diff exists)
kubectl --context kind-label-design-lab -n labels-lab \
  diff -f workload.yaml

# Apply the Deployment and Service
kubectl --context kind-label-design-lab -n labels-lab \
  apply -f workload.yaml

# Wait for the Deployment to satisfy rollout conditions
kubectl --context kind-label-design-lab -n labels-lab \
  rollout status deployment/nginx-demo --timeout=180s
```

If the Namespace already existed before this lab and holds someone else's resources, **stop and choose your own Namespace name** along with matching manifests. With `kubectl diff`, exit code 1 can indicate differences exist rather than an API error; exit codes greater than 1 typically indicate an error to investigate.

### 10.3. Inspect the Labeled Objects

```bash
# View the namespace and resources inside it
kubectl --context kind-label-design-lab get namespace labels-lab --show-labels
kubectl --context kind-label-design-lab -n labels-lab \
  get deployment,service,pod --show-labels

# Use the application label to view multiple object types
kubectl --context kind-label-design-lab -n labels-lab \
  get deployment,service,pod \
  -l 'app.kubernetes.io/name=nginx-demo'

# Display version and owner as columns
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -L app.kubernetes.io/version,example.com/owner-team
```

When successful, the new Pods carry `app.kubernetes.io/version=1.28.0`, `example.com/environment=lab`, and `example.com/owner-team=platform-learning`. The ready Pod count is typically 2 if the image pulls successfully and Nodes have enough resources.

**Important observation:** Namespace labels are properties of the Namespace; the Pods have environment/owner labels because **they were declared in the Pod template**, not because Kubernetes inherited them automatically.

### 10.4. Query by App, Version, Environment, and Owner

```bash
# All Pods of the application in the lab namespace
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/name=nginx-demo'

# Intersection of two conditions: app and environment
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/name=nginx-demo,example.com/environment=lab'

# Specific version
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/version=1.28.0'

# Owner team
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'example.com/owner-team=platform-learning'

# Selecting from a set of values
kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'example.com/environment in (lab,staging)'
```

Using a uniform convention lets you reuse these selectors in reporting scripts, event queries, or observability integrations. However, never use labels as authorization criteria: they are metadata editable by identities granted appropriate write permissions.

### 10.5. Inspect Service Selector and EndpointSlice

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  describe service nginx-demo

kubectl --context kind-label-design-lab -n labels-lab \
  get endpointslices -l kubernetes.io/service-name=nginx-demo

kubectl --context kind-label-design-lab -n labels-lab \
  get pods -l 'app.kubernetes.io/name=nginx-demo,app.kubernetes.io/instance=sample-shop-lab,app.kubernetes.io/component=frontend' -o wide
```

Verification targets:

1. Labels in `Service.spec.selector` match the Pods.
2. Application Pods reach Ready status.
3. EndpointSlice has backends belonging to the Service, reflecting the matching Pods.

If the Service has no ready endpoints, **do not immediately conclude the Service is broken**. The selector could be wrong, Pods might not be Ready, the Deployment might be failing to create Pods, or networking might not be working.

### 10.6. Test Service Access from Inside the Cluster

```bash
kubectl --context kind-label-design-lab -n labels-lab run service-check \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sh -c 'nslookup nginx-demo && wget -q -O - http://nginx-demo'

kubectl --context kind-label-design-lab -n labels-lab \
  get pod service-check -w

# After the Pod finishes, stop watch with Ctrl+C and inspect logs
kubectl --context kind-label-design-lab -n labels-lab \
  logs pod/service-check
```

If DNS and the Service dataplane are working, `nslookup` resolves the Service name and `wget` returns NGINX content. Pod `service-check` is a standalone test Pod; it does **not** carry all the Deployment's labels and is not a backend of Service `nginx-demo`.

You can also use `port-forward` to test from your workstation:

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  port-forward service/nginx-demo 8080:80
```

In another terminal, call `curl -i http://localhost:8080/`, then press `Ctrl+C` to close the tunnel. This is only a testing tool, not a way to expose production APIs.

### 10.7. Clean Up the Right Target

Run the following commands only if you created this Namespace and kind cluster specifically for the lab:

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  get deployment,service,pod

kubectl --context kind-label-design-lab \
  delete namespace labels-lab

# Only delete the local cluster if no workloads/data need to be kept
kind delete cluster --name label-design-lab
```

Deleting the Namespace deletes resources inside that namespace; deleting the kind cluster removes **the entire local cluster**, a much broader scope. Do not run these commands on a shared cluster.

## 11. Updating Version and Owner Without Breaking Selectors

When releasing a new version, two sources typically need to stay synchronized:

- **The image the application actually runs** and build provenance info.
- **The version label on the Pod template** so operators and management systems see the accurate version.

### 11.1. Safe Update Workflow

Suppose `orders-api` is moving from `2.4.1` to `2.4.2` in staging. In the versioned manifest:

```diff
 spec:
   template:
     metadata:
       labels:
-        app.kubernetes.io/version: "2.4.1"
+        app.kubernetes.io/version: "2.4.2"
     spec:
       containers:
         - name: api
-          image: registry.example.invalid/orders-api:2.4.1
+          image: registry.example.invalid/orders-api:2.4.2
```

This diff only illustrates the concept, not a standalone patch applicable to a full object. During review, verify that:

1. The version label matches the release version and the built image/digest.
2. `Deployment.spec.selector` **does not change**.
3. `Service.spec.selector` **does not change**, allowing the Service to select both old and new Pods during the rolling update.
4. Readiness probes and rollout settings ensure new Pods receive traffic only once ready.
5. Rollbacks must account for schemas/data and external dependencies; `rollout undo` does not automatically revert data.

During rollout, **both versions may coexist** temporarily. Querying by `app.kubernetes.io/version` helps track progress if labels are maintained accurately. Depending on strategy, old Pods scale down as new Pods become Ready/Available.

### 11.2. How Should Owner Team Transfers Be Handled?

Suppose `commerce-backend` hands over `orders-api` to `payments-platform`. Changing the ownership label:

```yaml
example.com/owner-team: payments-platform
```

is a **metadata and ownership process change**, not just a Kubernetes permission change. You must synchronize inventory, on-call schedules, RBAC if operational responsibility truly shifts, dashboards, and source-of-truth manifests.

If you modify `Deployment.spec.template.metadata.labels`, that changes the Pod template and can trigger a rollout. Consider aligning with a release window and checking PodDisruptionBudgets, resources, and policies. If you only modify `Deployment.metadata.labels`, running Pods will not automatically change their owner label.

**Do not put `owner-team` in selectors just to "ensure Pods belong to your team."** When ownership changes, that selector can make the workload hard to update or cause the Service to lose its backends.

## 12. Why Editing Labels with `kubectl` Can Cause Surprises

The CLI lets you label a resource directly:

```bash
# Only on a verified lab namespace
kubectl --context kind-label-design-lab \
  label namespace labels-lab example.com/cost-center=training --overwrite

# View result
kubectl --context kind-label-design-lab \
  get namespace labels-lab --show-labels
```

This command **edits the Namespace's label directly**; it does not add that label to Pods. If the Namespace is also managed via manifests/GitOps, manual changes can cause **drift** and get reverted on the next sync cycle.

### 12.1. Editing `Deployment.metadata.labels` Does Not Edit the Pod Template

Suppose you run:

```bash
kubectl --context kind-label-design-lab -n labels-lab \
  label deployment nginx-demo example.com/owner-team=team-b --overwrite
```

This operation only changes the label on the **Deployment object**; it does not update `spec.template.metadata.labels`, so Pods managed by the Deployment may retain `owner-team=platform-learning`. In real systems, update the source manifest and apply via review so labels stay consistent across layers.

### 12.2. Changing Identifying Labels on a Pod Can Drop Traffic

If a Pod is serving as a Service backend and you remove `app.kubernetes.io/name=nginx-demo`, that Pod may stop matching `Service.spec.selector`. EndpointSlice updates asynchronously, and the Service may stop routing new traffic to that Pod.

For Pods managed by a ReplicaSet, altering identifying labels also causes the controller to see a different set of Pods than expected. "Hot-patching" a Pod's label can result in new Pods being spun up or unwanted endpoint changes.

Therefore, this lab **does not ask you to delete or change selector labels directly on serving Pods**. Use `kubectl get` and `describe` to learn; when official changes are needed, update declarative manifests/Pod templates and preview the impact.

### 12.3. Changing a Deployment Selector Is Not a Simple Metadata Edit

In `apps/v1`, a Deployment's selector is immutable after creation. If an old identity label convention no longer fits, plan a migration: create a new Deployment/Service or shift traffic in controlled stages, rather than deleting a production Deployment just to fix one string.

Designing labels properly upfront avoids risky migrations later.

## 13. Labels in Networking, Scheduling, Policy, and Governance

Labels serve far more than `kubectl` searches:

### 13.1. Networking and Services

- Services use label selectors to select backend Pods.
- Ingress/Gateway usually routes to a Service; the Service's selector still governs the path to Pods.
- When readiness changes, the Service's ready endpoint set changes, even if labels stay unchanged.
- NetworkPolicy can select Pods/namespaces by labels. **The CNI/dataplane must support enforcing NetworkPolicy**; creating a policy object alone does not prove enforcement is active.

### 13.2. Scheduling

`nodeSelector` uses **Node labels**, not Pod labels. Example:

```yaml
spec:
  nodeSelector:
    example.com/node-pool: batch
```

This is an illustrative PodSpec snippet, not a complete Deployment. Node labels managed by infrastructure/platform teams can be used by the scheduler to choose matching Nodes. Do not set an `owner-team` label on a Pod expecting it to automatically pick Nodes belonging to that team.

Beyond `nodeSelector`, scheduling includes node affinity/anti-affinity, Pod affinity/anti-affinity, topology spread constraints, and taints/tolerations. Several of these mechanisms use labels on Nodes or Pods to express constraints. **Changing labels can affect scheduling of new Pods** without necessarily evicting or moving already-running Pods immediately.

### 13.3. RBAC and Security

Standard RBAC authorizes by resource type, verb, namespace, resource name, and related bindings; **do not treat environment or owner labels as authorization boundaries**.

For instance, `example.com/environment: prod` on a Pod does not automatically make `get pods` or `delete pods` permissions stricter or looser. Likewise, a Namespace labeled `owner-team=platform` does not automatically generate a RoleBinding granting permissions to the platform team.

However, labels **can influence other policies**: NetworkPolicy uses `namespaceSelector`, and admission controllers or external policy engines can filter resources by labels. When security workflows depend on labels, restrict who can modify labels and verify policy enforcement and manifest provenance.

### 13.4. Autoscaling and Observability

HPA can scale Deployment replicas based on metrics when configured. Labels like `app.kubernetes.io/name` or `environment` help dashboards group data, but **changing a label does not trigger HPA** and does not provision new Nodes.

When collecting metrics/logs, use application, instance, environment, and owner labels with stable values; avoid turning them into extremely long or per-request unique strings. Observability pipelines may require explicit relabeling and do not necessarily scrape all Kubernetes labels by default.

## 14. Designing a Label Standard for Multi-Application Teams

A workable convention needs a **schema**, an **allowed value set**, **owners**, **change rules**, and **verification**.

### 14.1. Proposed Internal Policy Table

| Field | Required? | Who Updates It? | When Does It Change? | Usable in Selectors? |
|---|---|---|---|---|
| `app.kubernetes.io/name` | Yes for app workloads | Repo/service owner | When app identity changes, rarely | **Yes** |
| `app.kubernetes.io/instance` | Yes if distinguishing instances | Deployment system | On instance creation/migration | **Yes** |
| `app.kubernetes.io/component` | Recommended for multi-role apps | Application team | When component architecture changes | **Yes** if stable |
| `app.kubernetes.io/part-of` | Recommended | Product/platform owner | When system is reorganized | Mainly inventory |
| `app.kubernetes.io/version` | Recommended on Pod template | CI/CD or release automation | **Every release** | **No** for stable selectors |
| `app.kubernetes.io/managed-by` | When a specific tool manages it | Helm/GitOps/manifests | When management tool changes | Mainly inventory |
| `example.com/environment` | Yes | Platform/CI | When environment changes | Not in default workload selectors |
| `example.com/owner-team` | Yes | Service catalog admin | On ownership handover | No |

Avoid writing a blanket policy that "every resource must have all labels" regardless of resource kind. For example, a Namespace may only need environment/owner; a Service may not need a version; ReplicaSets and Pods may carry extra controller-managed labels.

### 14.2. Checks to Enforce via CI/Admission

1. **Syntax:** valid keys/values, no spaces or oversized strings.
2. **Catalog values:** environment must be one of `dev`/`staging`/`prod`/`lab`; owner-team must exist in the official team list.
3. **Consistency:** application/instance/component labels on the Pod template match Deployment and Service selectors.
4. **Version:** Pod template version matches the intended release; image/digest is recorded and reviewed.
5. **Scope:** target namespace matches the environment; no unintended cluster-scoped resources.
6. **Permissions:** deployment accounts only hold scoped permissions; policies cannot be bypassed by arbitrarily changing labels.
7. **Rollout impact:** changes to the Pod template, including metadata, can trigger a rollout; evaluate resources and maintenance windows.

These checks can be implemented with manifest reviews, linters, schema validation, policy-as-code, or admission controllers depending on your tooling. **These are operational choices, not all features enabled out of the box on a fresh Kubernetes install.**

## 15. Troubleshooting Label and Selector Issues

### 15.1. Service Has No Endpoints Even Though Pods Are Running

Suppose Service `orders-api` selects:

```yaml
selector:
  app.kubernetes.io/name: orders-api
  app.kubernetes.io/instance: orders-staging
  app.kubernetes.io/component: api
```

However, Pods carry `app.kubernetes.io/component: backend` instead of `api`. The Service selector does not match, so the Service finds none of the intended Pods.

Verification workflow:

```bash
# Select the right context/namespace before diagnosing
kubectl --context staging-context -n orders-staging \
  describe service orders-api

kubectl --context staging-context -n orders-staging \
  get pods --show-labels

kubectl --context staging-context -n orders-staging \
  get pods -l 'app.kubernetes.io/name=orders-api,app.kubernetes.io/instance=orders-staging,app.kubernetes.io/component=api'

kubectl --context staging-context -n orders-staging \
  get endpointslices -l kubernetes.io/service-name=orders-api
```

`staging-context` and `orders-staging` in the example are placeholders; use a verified real context/namespace. Inspect the Service's actual label selector, Pod labels, readiness, and EndpointSlice. If the selector matches but Pods are not Ready, investigate probes/images/application health instead of arbitrarily changing labels.

### 15.2. Why Does Finding a Labeled Namespace Not Show Pods?

`kubectl get namespaces -l 'example.com/environment=prod'` only filters **Namespace objects**. It does not query Pods inside those namespaces.

Similarly, `kubectl get pods -A -l 'example.com/environment=prod'` searches for **Pods carrying that label**, and does not automatically return Pods merely because their Namespace carries `environment=prod`. If the Pod template lacks the label, the query will not return those Pods.

This is the distinction between "selecting namespaces by label" and "selecting Pods by label": the two objects have independent `metadata.labels`.

### 15.3. Version Label Does Not Match the Image

Common causes include:

- The pipeline ran `kubectl set image` without updating the version label in the Pod template.
- Only `Deployment.metadata.labels` was updated, forgetting `spec.template.metadata.labels`.
- An image tag was reused; actual Pods run a different image digest than expected.
- Old and new Pods exist simultaneously during a rolling update.

Checks to run:

```bash
kubectl --context staging-context -n orders-staging \
  get deployment orders-api -o yaml

kubectl --context staging-context -n orders-staging \
  get pods -l 'app.kubernetes.io/name=orders-api' \
  -L app.kubernetes.io/version

kubectl --context staging-context -n orders-staging \
  rollout history deployment/orders-api
```

Inspect `spec.template.metadata.labels`, `spec.template.spec.containers[].image`, and Pod status/`imageID`. When a rollout stalls, check Events/describe/logs; do not slap a new version label onto old Pods just to make a dashboard look good.

### 15.4. Common Symptoms Table

| Symptom | Check First | Possible Root Cause |
|---|---|---|
| `kubectl -l ...` returns no objects | Namespace/context, `--show-labels`, selector syntax | Wrong key/value, casing mismatch, Pod missing label, wrong target |
| Service has no endpoints | `describe service`, Pod labels, readiness, EndpointSlice | Selector mismatch or Pods not Ready |
| Deployment update rejected | `spec.selector`, `template.metadata.labels`, Events/API error | Immutable selector edited or selector mismatches template |
| Deployment Pods unexpectedly recreated | Pod `ownerReferences`, ReplicaSet, events, template changes | Template/Pod label change caused controller reconciliation |
| Owner report missing some Pods | Owner label on Namespace vs. Pod template | Assumed Namespace label auto-inherited; inconsistent values |
| HPA does not target the right workload | `scaleTargetRef`, HPA status, Deployment | HPA targets objects by name/reference, not simply by owner label |
| NetworkPolicy behaves unexpectedly | `namespaceSelector`/`podSelector`, enforcing CNI | Confused label scope or network backend does not enforce policy |
| New Pods `Pending` after Node label edit | Node labels, scheduling constraints | Node label used by `nodeSelector`/affinity no longer matches |
| Dashboard shows wrong version | Version label, Pod template, image/digest | Label out of sync with actual release |

### 15.5. Do Not Edit a Selector Before Knowing Who Uses It

A single label may simultaneously participate in:

- Deployment selectors and owner/controller relationships.
- Service selectors determining request routing.
- NetworkPolicy or admission policies.
- Scheduler affinity/topology rules.
- Dashboards or alerting systems.

Before changing a label convention already used in production, audit manifests, policies, and integrated tools. A value that looks like "decorative metadata" may actually be an input to a control mechanism.

## 16. Comprehensive Scenario: Rollout, On-Call, and Environment Filtering

A team operates `payments-api` in staging and production. After deploying a new release, the error rate rises in production. The team needs to identify new-version Pods, who is responsible, and which version the Service is routing traffic to.

Suppose the following convention is in place:

```yaml
app.kubernetes.io/name: payments-api
app.kubernetes.io/instance: payments-prod
app.kubernetes.io/component: api
app.kubernetes.io/part-of: commerce-platform
app.kubernetes.io/version: "3.2.0"
example.com/environment: prod
example.com/owner-team: payments-platform
```

Reasoning workflow:

1. **Verify target:** select the exact production context and namespace; do not rely on repo folder names or an old `current-context`.
2. **Identify workload:** filter by `name=payments-api` and `instance=payments-prod`; inspect the Deployment and active ReplicaSets.
3. **Compare versions:** use `-L app.kubernetes.io/version` to distinguish old/new Pod sets while also checking actual images/digests.
4. **Inspect Service:** Service selector uses only stable identity; inspect EndpointSlices and readiness to see which Pods are ready to receive requests.
5. **Identify team:** `owner-team` locates the runbook/on-call in the service catalog; RBAC still governs who is allowed to make changes.
6. **Debug the actual failure:** check Events, logs, metrics, and data compatibility. If rolling back, assess database/schema impacts separately.
7. **Fix source config:** update version/image/owner labels through the pipeline or proper manifest workflow, then verify after rollout.

Here labels help you **observe the right resource set** and trace ownership; Deployment/Service controllers and probes remain the actual mechanisms controlling replica counts and ready backends.

## 17. Self-Check Exercises

### Exercise 1 — Choose Labels for the Right Purpose

For an `inventory-api` in production, version `4.1.0`, owned by `supply-backend`, write a metadata label set containing at least:

- `app.kubernetes.io/name` and `app.kubernetes.io/instance`.
- `app.kubernetes.io/version`.
- Your organization's environment label.
- Your organization's owner-team label.

Then explain which labels you would place in `Deployment.spec.selector.matchLabels` and **why you do not put version or owner there**.

### Exercise 2 — Predict Selector Results

Suppose four Pods exist in the same namespace:

| Pod | `app.kubernetes.io/name` | `app.kubernetes.io/version` | `example.com/environment` |
|---|---|---|---|
| A | `orders-api` | `2.4.1` | `staging` |
| B | `orders-api` | `2.4.2` | `staging` |
| C | `orders-api` | `2.4.2` | `prod` |
| D | `catalog-api` | `1.7.0` | `staging` |

Answer:

1. Which Pods does selector `app.kubernetes.io/name=orders-api` return?
2. Which Pods does selector `app.kubernetes.io/name=orders-api,example.com/environment=staging` return?
3. Which Pods does selector `app.kubernetes.io/version in (2.4.1,2.4.2)` return?
4. If a Service should select both A and B, which stable keys should it use?

**Hint:** A, B, and C share the application; A and B share staging; version is a useful filtering dimension, but Services should not lock onto a specific version during rollouts.

### Exercise 3 — Diagnose a Service with No Backends

A Service has `spec.selector.app.kubernetes.io/component=api`, while all new Pods carry `component=backend`. The Deployment still shows `readyReplicas=3`.

Explain:

- Why can the Deployment be Ready while the Service has no matching endpoints?
- Which `kubectl get`/`describe` commands would you run to verify?
- Should you edit the Pod template, the Service selector, or both? What constraints must you evaluate before modifying either?

**Hint:** understand the intended selector from the original design and active policies. Never conclude "just changing any Pod label is enough" without checking the Deployment selector and blast radius.

### Exercise 4 — Namespace Labels vs. Pod Labels

Namespace `production` has `example.com/environment=prod`. A Pod inside it only has `app.kubernetes.io/name=orders-api`.

Why might `kubectl get pods -n production -l 'example.com/environment=prod'` fail to return this Pod? Which section of the Deployment must change so new Pods carry the right environment? If you only label the Namespace directly, do RBAC and network policies automatically match Pod labels?

### Exercise 5 — Review Before Changing

A PR makes this change:

```diff
 spec:
   selector:
     matchLabels:
       app.kubernetes.io/name: orders-api
-      app.kubernetes.io/version: "2.4.1"
+      app.kubernetes.io/version: "2.4.2"
```

Identify the design issue. For an existing Deployment, changing this selector can be rejected by the API because the field is immutable; even for a new Deployment, putting version in the selector is still unsuitable for rolling updates. Propose a stable selector and the right place for the version label.

### Review Questions

1. How do labels differ from Namespaces and annotations?
2. Why should you use `app.kubernetes.io/*` for application identity metadata?
3. When is a DNS prefix needed for custom labels? Why should you not use the `kubernetes.io/` prefix on your own?
4. What is the typical maximum length of a label value? Why can SemVer strings with a plus sign fail validation as values?
5. How does `Deployment.metadata.labels` differ from `Deployment.spec.template.metadata.labels`?
6. Why should a Service selector not include `app.kubernetes.io/version`?
7. Does a Namespace with label `owner-team` cause Pods to inherit it?
8. What does `kubectl -l` with two comma-separated conditions mean?
9. Does an `owner-team` label grant RBAC permissions?
10. How can changing Pod or Node labels affect Services, NetworkPolicies, and scheduling?

## 18. Summary

**Labels are key–value metadata for classifying and selecting Kubernetes resources.** For multi-environment applications, standardize app/instance/component labels using `app.kubernetes.io/*`, and use custom prefixed labels for environment and owner team. Version is valuable observability metadata, but changes with each release.

Three core principles to remember:

1. **Selectors should rely on stable identities.** Deployments and Services must select the right Pods across updates without depending on version or owner-team.
2. **Labels exist on each specific object.** Labels on Namespaces, Deployments, Services, and Pod templates do not automatically sync with one another; declare them consistently via manifests/CI.
3. **Metadata must reflect reality and be verified.** Labels do not replace RBAC, readiness, image provenance, or application checks; changing labels can directly impact traffic, policies, and scheduling.

When labels are designed properly from the start, you can look up workloads by application, version, environment, and owner; roll out new releases, observe rollouts, diagnose Services, and manage Kubernetes consistently according to desired-state principles.
