# Filtering Data with Label Selectors, Field Selectors, JSONPath, or Custom Formatting

When a Kubernetes cluster has only a handful of Pods, `kubectl get pods` is usually enough to inspect the system. But in environments with many namespaces, hundreds of Deployments and Services, and thousands of Pods, reading the whole list and searching manually is slow and error-prone. `kubectl` provides mechanisms to **select objects** and **format results** to answer questions like: "Which app's Pods are running on this node?", "Which Deployments belong to staging?", "Which Pods are not in Running phase yet?", or "How do I print each Pod's name, node, and phase in a table to inspect?"

This lesson belongs to the **kubectl and kubeconfig** chapter, supporting Kubernetes operations based on desired state: deploying, updating, monitoring, and troubleshooting workloads such as Pods, Deployments, Services, and resources related to networking, storage, scheduling, RBAC, and autoscaling.

After completing it, you will be able to:

- Distinguish **label selectors** and **field selectors** from **JSONPath** extraction and **custom-columns** formatting.
- Write `kubectl get` queries with explicit namespace/context selection and narrow results at the API server whenever possible.
- Use equality, inequality, set-based, existence, and non-existence label conditions; use field selectors for fields supported by each resource type.
- Extract nested fields, lists, and filtered items with JSONPath; build custom tables with `custom-columns`.
- Combine filters and outputs to monitor rollouts, identify Pods on a node, and isolate workload issues.
- Recognize common errors involving shell quoting, missing fields, phase vs. Ready states, RBAC permissions, and namespace scope.

## 1. Mental model: select objects first, format afterward

A `kubectl get` command splits into distinct stages:

~~~mermaid
flowchart LR
    C["Context + namespace + RBAC permissions"] --> API["Kubernetes API server"]
    L["Label selector (-l)"] --> API
    F["Field selector (--field-selector)"] --> API
    API --> R["Matching objects list"]
    R --> P["Client-side formatting in kubectl: -o, JSONPath, custom-columns"]
    P --> T["Output: names / table / JSON / YAML"]
~~~

| Tool | Primary purpose | Where it runs | Example question |
| --- | --- | --- | --- |
| **Label selector**: `-l` or `--selector` | Select objects by `metadata.labels` | API server | Which Pods have `app=checkout` and `env=prod`? |
| **Field selector**: `--field-selector` | Select objects by **supported API fields** | API server | Which Pods have `spec.nodeName=worker-1`? |
| **JSONPath**: `-o jsonpath=...` | Extract values from JSON, optionally iterating/filtering locally | `kubectl` after receiving data | Print each Pod's name and phase |
| **Custom columns**: `-o custom-columns=...` | Display a table with chosen columns | `kubectl` after receiving data | Show Pod, node, phase, labels |
| **Other outputs**: `-o wide/json/yaml/name`, `--show-labels`, `-L` | Adjust detail level/display format | `kubectl` | View Pod IP, YAML record, or resource names |

**Key point:** `-l` and `--field-selector` reduce the number of objects returned directly in the API request when supported by the resource type; `JSONPath` and `custom-columns` primarily govern **how received objects are processed and displayed**. Using JSONPath to print fewer lines does not mean the API server sent fewer objects.

## 2. Confirm the right cluster, namespace, and permissions before filtering

`kubectl` uses **kubeconfig** to pick the context (cluster + credentials + default namespace, if any). A syntactically valid filter query run against the wrong context returns data from a different cluster; omitting `-n` may search only the current context's default namespace.

Safe read commands:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl get namespaces
~~~

Query scopes:

~~~bash
# Specific namespace only
kubectl -n production get pods

# Namespaces the account has permission to list
kubectl get pods -A

# Explicit context without modifying kubeconfig default context
kubectl --context=<CONTEXT_NAME> -n production get deployments
~~~

`-A` equals `--all-namespaces` for namespaced resources. Cluster-scoped resources like Node do not need a namespace. When lacking list permissions, the API can return `Forbidden`; that **does not prove the resource does not exist**.

Verify permissions:

~~~bash
kubectl auth can-i list pods -n production
kubectl auth can-i list deployments --all-namespaces
kubectl auth can-i get pods -n production
~~~

Getting one object by name (`get`) and listing a collection (`list`) are separate RBAC permissions. Using `kubectl get pods -l ...` normally requires **list** permission. Label selectors do not replace authorization and never bypass RBAC.

In the examples below, replace `production`, `<CONTEXT_NAME>`, `<NODE_NAME>`, and `<...>` placeholders with real values. Do not run commands against production without confirming the target context.

## 3. Label selector: selecting resources by metadata.labels

A **label** is a key–value pair attached to `metadata.labels` for grouping and selecting objects. Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
  namespace: production
  labels:
    app: checkout
    environment: production
    tier: backend
    app.kubernetes.io/part-of: shop
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
~~~

A label selector can match this Pod by application, environment, functional tier, or other labels. Labels are metadata managed by users or controllers; they are **not proof that a Pod is Ready** and **do not create owner–dependent relationships**.

### 3.1. Equality and inequality conditions

~~~bash
# app equals checkout
kubectl -n production get pods -l app=checkout

# == is equivalent to =
kubectl -n production get pods -l 'app==checkout'

# environment not equal to production
kubectl -n production get pods -l 'environment!=production'

# Multiple conditions separated by commas: logical AND
kubectl -n production get pods -l 'app=checkout,environment=production'
~~~

Often overlooked detail: `environment!=production` **also matches objects that have no `environment` label at all**. If you mean "has the `environment` label, and its value is not `production`," add an existence condition:

~~~bash
kubectl -n production get pods -l 'environment,environment!=production'
~~~

### 3.2. Set-based conditions

~~~bash
# Match production or staging
kubectl get pods -A -l 'environment in (production,staging)'

# Exclude these environment values; may still match objects lacking the environment label
kubectl get pods -A -l 'environment notin (development,testing)'

# Combine conditions with AND
kubectl -n production get deployments -l 'app=checkout,tier in (api,worker)'
~~~

`in` and `notin` are helpful when objects span multiple environments or functional groups. Within a single selector, commas combine conditions using **AND**, not a general OR across different keys. If you need a complex OR condition like "`app=checkout` **or** `team=payments`," run two queries or standardize a grouping label rather than assuming arbitrary boolean expressions are supported.

### 3.3. Selecting label existence or absence

~~~bash
# Has key environment, regardless of value
kubectl -n production get pods -l environment

# Does not have key debug
kubectl -n production get pods -l '!debug'

# Has app and does not have maintenance
kubectl -n production get pods -l 'app,!maintenance'
~~~

**Absence vs. empty value:** a label `debug: ""` still has the key `debug`. The condition `!debug` only matches objects **without that key**.

### 3.4. Viewing labels and dedicated label columns

~~~bash
kubectl -n production get pods --show-labels
kubectl -n production get pods -L app -L environment
kubectl -n production get deployments -l app=checkout --show-labels
~~~

`--show-labels` displays all labels in one column; `-L` (`--label-columns`) turns each specified label key into its own column. Missing labels render as a placeholder, usually `<none>`, depending on output format.

### 3.5. Label design rules for reliable filtering

A consistent label set should answer at least: **which app, which component, which environment, and which team manages it**. Kubernetes recommends standard labels such as:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/instance: checkout-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: storefront
    app.kubernetes.io/managed-by: helm
~~~

Do not assume every project has all of these labels: check the actual manifests/Helm charts. Components like Service, ReplicaSet, and NetworkPolicy also use selectors; **changing labels or selectors arbitrarily can cause a Service to lose endpoints, a controller to lose track of Pods, or a NetworkPolicy to apply to the wrong scope**.

In Kubernetes, many controller selectors are immutable after creation, such as `Deployment.spec.selector` in `apps/v1`; standardize labels upfront.

## 4. Field selector: filtering by API-supported fields

**Field selectors** filter objects by the value of specific API fields. Unlike labels, supported fields are not arbitrary and vary by resource type.

Practical Pod examples:

~~~bash
# Only Pods in phase Running
kubectl -n production get pods --field-selector=status.phase=Running

# Pods not in phase Running
kubectl -n production get pods --field-selector='status.phase!=Running'

# Pods scheduled onto a specific node
kubectl get pods -A --field-selector='spec.nodeName=<NODE_NAME>'

# Match a single Pod by exact name using field selector
kubectl -n production get pods --field-selector='metadata.name=checkout-api-xyz'
~~~

Commonly supported Pod fields include `metadata.name`, `metadata.namespace`, `spec.nodeName`, and `status.phase`. Other Kinds support different fields, such as Event or Secret fields; check the specific Kind's API/docs rather than inferring support from JSON readability.

### 4.1. Field selector operators

Common operators are `=`, `==`, and `!=`:

~~~bash
kubectl -n production get pods --field-selector='status.phase=Pending'
kubectl -n production get pods --field-selector='status.phase!=Succeeded'
kubectl -n production get pods --field-selector='metadata.namespace=production,status.phase=Running'
~~~

Commas combine conditions with **AND**. Field selectors **do not support `in`, `notin`, or existence checks like label selectors**. Keep in mind `metadata.namespace` makes sense only for appropriate resource types and query scopes; the third example mainly illustrates syntax, since `-n production` already narrows the namespace.

Querying an unsupported field fails:

~~~bash
# INVALID example for Pod: API does not support this field selector
kubectl get pods --field-selector='spec.containers[0].image=nginx'
~~~

The API server typically returns `BadRequest` stating the field label is not supported. To extract images, use `-o custom-columns` or JSONPath; to **filter by image** at scale, standardize labels, use an inventory tool, or filter JSON client-side after a tightly scoped query.

### 4.2. `status.phase` does not equal Ready

Common Pod phases are `Pending`, `Running`, `Succeeded`, `Failed`, and `Unknown`. `CrashLoopBackOff`, `ImagePullBackOff`, or `ContainerCreating` are container reasons/statuses formatted by `kubectl`, **not values of `Pod.status.phase`**.

Therefore:

~~~bash
kubectl -n production get pods --field-selector='status.phase=Running'
~~~

does not guarantee every returned Pod is **Ready** or serving traffic. Check `status.conditions`, `containerStatuses`, readiness probes, and Deployment status/conditions when diagnosing.

### 4.3. Comparing label and field selectors

| Criterion | Label selector | Field selector |
| --- | --- | --- |
| Data source | `metadata.labels` | Specific server-supported API fields |
| Value organization | Groupings attached by users/controllers | Object/API attributes, such as node or phase |
| Operators | Equality, inequality, `in`, `notin`, exists, does not exist | Equality, inequality |
| Flexibility | Can design custom label keys | Limited to server-supported fields |
| Example | Find all Pods with `app=checkout` | Find all Pods scheduled on `worker-1` |
| Common pitfall | Missing/inconsistent labels skew results | Being readable in JSON does not mean filterable by field selector |

## 5. Combining label and field selectors in one query

Both selector types can be used together. The API returns objects satisfying **all** namespace scope, label conditions, and field conditions simultaneously:

~~~bash
# Checkout Pods in production already in Running phase
kubectl -n production get pods \
  -l 'app=checkout,environment=production' \
  --field-selector='status.phase=Running'

# Checkout Pods running on a specific node
kubectl -n production get pods \
  -l app=checkout \
  --field-selector='spec.nodeName=<NODE_NAME>' \
  -o wide

# Pending Pods in environments carrying the environment label
kubectl get pods -A \
  -l environment \
  --field-selector='status.phase=Pending'
~~~

Examples use `\` for line continuation in **Bash/Unix shells**. On Windows PowerShell, enter each command on one line or use PowerShell's continuation syntax; do not copy `\` as a line continuation character into PowerShell.

**Distinguish the two filters:** `app=checkout` is a label; `spec.nodeName=<NODE_NAME>` is a field. Typing `-l spec.nodeName=worker-1` searches for a **label with that key**, not actual node assignment.

## 6. JSONPath: extracting fields and iterating object lists

`-o jsonpath=...` evaluates JSONPath expressions supported by `kubectl` to print one or more fields from Kubernetes objects as JSON-structured data. It is especially useful for extracting **an exact set of values** to read or feed into scripts.

### 6.1. Key syntax patterns

| Expression | Meaning |
| --- | --- |
| `{.metadata.name}` | Name of **a single object** |
| `{.items[*].metadata.name}` | Names of every element in a List |
| `{range .items[*]}...{end}` | Iterate over each element for line-by-line formatting |
| `{.spec.nodeName}` | Node assigned to a Pod |
| `{.status.phase}` | Phase of a Pod |
| `{"\n"}`, `{"\t"}` | Print newline / tab character |
| `{.metadata.labels.app}` | Value of the `app` label |
| `{.metadata.labels.app\.kubernetes\.io/name}` | Read a label whose key contains `.` |

Single named object example:

~~~bash
kubectl -n production get pod <POD_NAME> \
  -o jsonpath='{.metadata.name}'
~~~

Output may **omit a trailing newline**. For lists of Pods, use `range`:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
~~~

Print name, node, and phase:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}{end}'
~~~

`spec.nodeName` may be absent before the scheduler places the Pod, leaving an empty column. If you want a readable table with placeholders, `custom-columns` is usually cleaner.

### 6.2. Accessing arrays and nested fields

Get container names declared in a Pod:

~~~bash
kubectl -n production get pod <POD_NAME> \
  -o jsonpath='{.spec.containers[*].name}'
~~~

Get container images:

~~~bash
kubectl -n production get pod <POD_NAME> \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}'
~~~

If a Pod has `initContainers`, init-based sidecars, or `ephemeralContainers`, `.spec.containers` **does not contain those groups**. Query the appropriate PodSpec path for your operational check.

### 6.3. Using JSONPath filters on received results

Example filtering Pod elements by phase within the **retrieved list**:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[?(@.status.phase=="Running")]}{.metadata.name}{"\n"}{end}'
~~~

Expressions like `?(@....)` select array items matching JSONPath predicates supported by `kubectl`. Yet for `status.phase`, **prefer a field selector** because the API server filters directly:

~~~bash
kubectl -n production get pods \
  --field-selector='status.phase=Running' \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
~~~

Do not assume `kubectl`'s JSONPath implements every JSONPath extension found online. Specifically, **regex is not supported in `kubectl` JSONPath filters**; for complex pattern matching or deep data processing, use `-o json` with a tool like `jq` on your workstation.

### 6.4. Label keys with dots and slashes

Kubernetes recommends labels like `app.kubernetes.io/name`. Because dots have special meaning in dot-notation JSONPath, escape them:

~~~bash
kubectl -n production get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.labels.app\.kubernetes\.io/name}{"\n"}{end}'
~~~

Since special characters appear in label keys, omitting `\` before dots easily breaks extraction. Inspect `-o json` to verify exact key structure when needed.

### 6.5. Quoting in Bash and PowerShell

Examples wrap JSONPath expressions in single quotes so Bash preserves `{...}`, inner double quotes, and `\`. In **Windows PowerShell**, especially Windows PowerShell 5.1 passing arguments with double quotes to native executables, argument parsing can behave differently. When hitting strange template errors:

- Test a simple `{.metadata.name}` expression first.
- Put the command on one line and verify the **actual argument string** passed.
- For complex templates, save the JSONPath expression to a local file on **your workstation** and use `-o jsonpath-file=<PATH>` to avoid nested quoting.
- For critical automation, export `-o json` and use a proper JSON parser rather than parsing formatted text.

Never swap quotes or escape characters blindly without checking which shell you are running in.

## 7. custom-columns: building readable tables with chosen fields

When you want a table with headers, fixed columns, and placeholders for missing values, `-o custom-columns` is convenient.

~~~bash
kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase'
~~~

Illustrative output example:

~~~text
NAME                        NODE       PHASE
checkout-7dfc9-abc12        worker-1   Running
checkout-7dfc9-def34        worker-2   Running
checkout-7dfc9-ghi56        <none>     Pending
~~~

Expressions after `:` are paths into each object's fields; they are not server-side field selectors used to filter objects.

### 7.1. Adding labels or container details

~~~bash
kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,APP:.metadata.labels.app,ENV:.metadata.labels.environment,NODE:.spec.nodeName,PHASE:.status.phase'

kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,IMAGES:.spec.containers[*].image,READY:.status.containerStatuses[*].ready'
~~~

In the `READY` column, if a Pod has multiple containers, output can be a **list of boolean values**, not the Pod's overall Ready condition. To determine Pod readiness, check `status.conditions` and `kubectl get pods`/`describe`.

### 7.2. Sorting, hiding headers, and built-in formats

~~~bash
# Sort by creation timestamp
kubectl -n production get pods \
  --sort-by=.metadata.creationTimestamp \
  -o custom-columns='NAME:.metadata.name,CREATED:.metadata.creationTimestamp,PHASE:.status.phase'

# Print only resource/name strings
kubectl -n production get pods -o name

# Show additional server-provided columns such as Pod IP and node
kubectl -n production get pods -o wide

# Omit table headers
kubectl -n production get pods \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName' \
  --no-headers
~~~

`--sort-by` uses a JSONPath-style path to sort retrieved objects client-side; it is **not a server-side selector**. For huge datasets, narrow with namespace/label/field selectors first before sorting or formatting.

### 7.3. Using a column definition file for long queries

On your workstation, create `pod-columns.txt` containing **a single line mapping** column headers to field paths:

~~~text
NAME:.metadata.name,NAMESPACE:.metadata.namespace,NODE:.spec.nodeName,PHASE:.status.phase
~~~

Then run:

~~~bash
kubectl get pods -A -o custom-columns-file=pod-columns.txt
~~~

**Note:** `custom-columns-file` uses comma-separated `HEADER:JSONPath` pairs, just like inline `custom-columns`. This avoids shell quoting headaches on long commands.

## 8. Hands-on lab: filtering consistently labeled workloads

### 8.1. Prerequisites and lab setup

This lab needs a test cluster and `kubectl` permissions to create namespaces, Deployments, and Services. Create resources only inside namespace **`selector-lab`**. You will deploy:

- Frontend Deployment `web-prod` with `app=web`, `environment=production`.
- Frontend Deployment `web-staging` with `app=web`, `environment=staging`.
- Backend Deployment `worker-prod` with `app=worker`, `environment=production`.
- Service `web-prod` selecting only **production** frontend Pods so staging traffic is not mixed in.

Create the namespace:

~~~bash
kubectl create namespace selector-lab
~~~

Save the manifest below as `selector-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-prod
  namespace: selector-lab
  labels:
    app: web
    environment: production
    tier: frontend
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
      environment: production
      tier: frontend
  template:
    metadata:
      labels:
        app: web
        environment: production
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-staging
  namespace: selector-lab
  labels:
    app: web
    environment: staging
    tier: frontend
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
      environment: staging
      tier: frontend
  template:
    metadata:
      labels:
        app: web
        environment: staging
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker-prod
  namespace: selector-lab
  labels:
    app: worker
    environment: production
    tier: backend
spec:
  replicas: 1
  selector:
    matchLabels:
      app: worker
      environment: production
      tier: backend
  template:
    metadata:
      labels:
        app: worker
        environment: production
        tier: backend
    spec:
      containers:
        - name: worker
          image: busybox:1.36
          command: ["sh", "-c", "while true; do sleep 600; done"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-prod
  namespace: selector-lab
  labels:
    app: web
    environment: production
spec:
  selector:
    app: web
    environment: production
    tier: frontend
  ports:
    - port: 80
      targetPort: 80
~~~

Notice the distinction: labels under `Deployment.metadata.labels` help **filter Deployments**; labels under `spec.template.metadata.labels` are attached to created Pods; and `spec.selector.matchLabels` lets the Deployment/ReplicaSet identify Pods it manages. The Service selects Pods via `spec.selector`. In this lab, we intentionally keep labels consistent across levels.

Deploy and wait for readiness:

~~~bash
kubectl apply -f selector-lab.yaml
kubectl -n selector-lab rollout status deployment/web-prod
kubectl -n selector-lab rollout status deployment/web-staging
kubectl -n selector-lab rollout status deployment/worker-prod
kubectl -n selector-lab get deployments,pods,services --show-labels
~~~

If quota, node capacity, image pull, or CNI issues occur, rollouts may stall; filtering exercises still work on existing objects, though you should note unconverged Pod states.

### 8.2. Exercise A — Label filtering

~~~bash
# Only web app Pods
kubectl -n selector-lab get pods -l app=web

# Only production Pods
kubectl -n selector-lab get pods -l environment=production

# Only frontends in either environment
kubectl -n selector-lab get pods -l 'environment in (production,staging),tier=frontend'

# Only production workloads at Deployment level
kubectl -n selector-lab get deployments -l environment=production

# Print explicit label columns
kubectl -n selector-lab get pods -L app -L environment -L tier
~~~

According to the lab's desired state once Deployments create all Pods:

| Query | Expected Pod count | Why |
| --- | ---: | --- |
| `-l app=web` | 3 | Two Pods from `web-prod`, one Pod from `web-staging` |
| `-l environment=production` | 3 | Two `web-prod` and one `worker-prod` |
| `-l 'environment in (production,staging),tier=frontend'` | 3 | Three frontends across the two environments |
| `-l 'app=worker,environment=production'` | 1 | One `worker-prod` backend |

These are **desired Pod counts**, not guarantees at every instant. If a rollout is incomplete or a controller is replacing Pods, results differ. Check `Deployment.status` and events to explain discrepancies.

### 8.3. Exercise B — Field filtering

~~~bash
# Pods not yet reconciled to Running phase
kubectl -n selector-lab get pods --field-selector='status.phase!=Running'

# Pods in Running phase belonging to production
kubectl -n selector-lab get pods \
  -l environment=production \
  --field-selector='status.phase=Running'
~~~

To test `spec.nodeName`, first list actual nodes:

~~~bash
kubectl -n selector-lab get pods -o wide
~~~

Then replace `<NODE_NAME>` with a node currently running Pods:

~~~bash
kubectl -n selector-lab get pods \
  --field-selector='spec.nodeName=<NODE_NAME>' \
  -o wide
~~~

Results include only Pods in `selector-lab` scheduled to that node. To view across all permitted namespaces, replace `-n selector-lab` with `-A`.

### 8.4. Exercise C — JSONPath and custom tables

Extract a list of Pod names:

~~~bash
kubectl -n selector-lab get pods -l app=web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}'
~~~

Extract name, environment label, and phase:

~~~bash
kubectl -n selector-lab get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.labels.environment}{"\t"}{.status.phase}{"\n"}{end}'
~~~

Switch to a table:

~~~bash
kubectl -n selector-lab get pods \
  -o custom-columns='NAME:.metadata.name,APP:.metadata.labels.app,ENV:.metadata.labels.environment,NODE:.spec.nodeName,PHASE:.status.phase'
~~~

You can see one tool handles **dataset filtering**, one handles **value extraction**, and one handles **table presentation**—and all three combine in a single command.

### 8.5. Exercise D — Verifying Service selects the right Pods

~~~bash
kubectl -n selector-lab get service web-prod -o yaml
kubectl -n selector-lab get pods -l 'app=web,environment=production,tier=frontend'
kubectl -n selector-lab get endpointslices -l kubernetes.io/service-name=web-prod
~~~

The Service selector should match the two `web-prod` Pods when eligible; staging Pods **are excluded**. EndpointSlice reflects endpoints after controllers observe live state; never claim a Pod is receiving traffic merely because its labels match the selector.

### 8.6. Cleaning up the lab

Only when the namespace was created **solely for this lab** and holds no resources to keep:

~~~bash
kubectl delete namespace selector-lab
~~~

Deleting the namespace removes all namespaced resources inside it. Never run this on shared team or production namespaces.

## 9. Practical monitoring and troubleshooting scenarios

### 9.1. Investigating Pending Pods across nodes

To check Pods not Running across the cluster:

~~~bash
kubectl get pods -A --field-selector='status.phase!=Running' -o wide
~~~

Results may include `Succeeded` or `Failed` Pods, not all of which indicate active errors. To focus specifically on `Pending` Pods:

~~~bash
kubectl get pods -A --field-selector='status.phase=Pending' -o wide
~~~

Then run `kubectl -n <NAMESPACE> describe pod <POD_NAME>` to inspect scheduling events, image pulls, volume binding, and node conditions. Do not blame every Pending Pod on the scheduler: a Pod may already have a node assigned while runtime/CNI/CSI setup is still pending.

### 9.2. Listing workloads by ownership/environment

~~~bash
# Deployments by organization-defined team label
kubectl get deployments -A -l team=payments

# Pods belonging to an app in one namespace with node info
kubectl -n production get pods -l app=checkout -o wide

# Services with an app label (if the Service itself carries that label)
kubectl -n production get services -l app=checkout
~~~

**A Service's selector is not the Service's `metadata.labels`.** `kubectl get services -l app=checkout` only finds Services **labeled** `metadata.labels.app=checkout`; it does not find Services with `spec.selector.app=checkout`. To inspect a Service's selector, run `kubectl get service <NAME> -o yaml` or extract `.spec.selector` with JSONPath.

### 9.3. Checking unready Deployments

~~~bash
kubectl -n production get deployments \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
~~~

`DESIRED` is requested replicas; `READY` and `AVAILABLE` reflect reconciled state. If status values are missing or lower than desired, inspect `kubectl describe deployment`, ReplicaSets, Pods, and events. `custom-columns` only surfaces values quickly and **does not prove the cause**.

### 9.4. Checking HPA and labeled resources

~~~bash
kubectl -n production get hpa
kubectl -n production get hpa \
  -o custom-columns='NAME:.metadata.name,MIN:.spec.minReplicas,MAX:.spec.maxReplicas,TARGET_KIND:.spec.scaleTargetRef.kind,TARGET_NAME:.spec.scaleTargetRef.name'
~~~

HPA updates desired replicas via the Scale API; if Deployment replicas change after `kubectl scale`, check the associated HPA/controller. This shows why inspecting **spec/status** and selecting the right fields beats reading only Pod tables.

### 9.5. Viewing resources by creation time

~~~bash
kubectl -n production get pods \
  -l app=checkout \
  --sort-by=.metadata.creationTimestamp \
  -o custom-columns='NAME:.metadata.name,CREATED:.metadata.creationTimestamp,NODE:.spec.nodeName,PHASE:.status.phase'
~~~

This helps compare older and newer Pods during a rollout. Still, a newer Pod does not guarantee the right app version: inspect images, labels, ReplicaSet `ownerReferences`, and Deployment status.

## 10. Common errors and how to distinguish them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `No resources found` | Wrong namespace/context, missing/wrong label, unmatched field selector | Check `current-context`, `-n`/`-A`, `--show-labels`, remove filters one by one |
| `Forbidden` | Missing RBAC `list`/`get` | `kubectl auth can-i list <resource> -n <ns>`; do not escalate privileges arbitrarily |
| `field label not supported` | Using field selector on unsupported API field | Check supported field selectors for that Kind; use JSONPath to display |
| `-l spec.nodeName=...` returns no Pods | Filtering for a label named `spec.nodeName` rather than a field | Use `--field-selector='spec.nodeName=...'` |
| JSONPath prints nothing | Wrong path; missing field; `.items` used on single object; quoting issue | Check `-o json`; test simple expression; distinguish object vs. List |
| JSONPath missing newlines | Template prints values sequentially | Use `range` with `{"\n"}` |
| Dotted label missing in JSONPath | Unescaped `\.` in JSONPath | Check `metadata.labels`; escape dots |
| `READY` column shows multiple `true/false` | Printing `containerStatuses[*].ready` across containers | Check Pod conditions or `kubectl get pods` |
| Pod in Running phase yet app fails | Running does not mean container Ready or HTTP healthy | `kubectl describe pod`, logs, readiness probes |
| Service has no endpoints despite labeled Pods | Pods not Ready, mismatched Service selector, networking/EndpointSlice not updated | Compare `spec.selector`, Pod labels, and EndpointSlices |
| `-A -o json` very slow/huge output | Client downloading and parsing many objects locally | Narrow by namespace, `-l`/field selector, and fetch only needed data |
| Results change between two runs | Controller reconciling, rolling update, or Pod replacement | Check UID, timestamps, status, rollout, and events |

### Practice querying from broad to narrow

When unsure why a query returns empty:

1. Confirm context and namespace are right.
2. List a small set without selectors, e.g., `kubectl -n <NS> get pods --show-labels`.
3. Add **one label selector** and inspect the count.
4. Add a Kind-supported field selector.
5. Finally add JSONPath/`custom-columns`; if output is blank, inspect `-o yaml` or `-o json` on **a single object**.

This separates **no matching objects** from **objects exist, but display syntax is wrong**.

## 11. Performance, security, and automation suitability

### 11.1. Narrow on the server whenever possible

With thousands of Pods, prefer:

~~~bash
kubectl -n production get pods -l app=checkout \
  --field-selector='status.phase=Running' \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName'
~~~

instead of fetching all Pods across all namespaces and filtering later with JSONPath. Server-side selectors reduce data transfer; actual efficiency also depends on Kubernetes storage/indexing and query conditions.

### 11.2. Human-readable output is rarely ideal for machines

`custom-columns` is optimized for human readers. When a script needs stable structured data, prefer:

~~~bash
kubectl -n production get pods -l app=checkout -o json
~~~

and parse with a JSON library or `jq` in automation. Avoid slicing default `kubectl get` table output with `grep`/`awk` in critical programs: default columns and whitespace can change, and missing fields break column splitting.

With `kubectl get -o json` or YAML, always weigh exposure risk when logging, copying, or storing output. Specifically, `Secret` objects have base64-encoded data **which is not cryptographic protection**. Extract and log only required fields.

### 11.3. Do not use `get` output as your sole synchronization mechanism

Controllers continually reconcile state; resources can disappear or be created between commands. A `kubectl get` snapshot is a **point-in-time picture**, not an invariance guarantee. In deployment scripts, use condition waits where appropriate:

~~~bash
kubectl -n production rollout status deployment/<DEPLOYMENT_NAME>
kubectl -n production wait --for=condition=Ready pod -l app=checkout --timeout=120s
~~~

**Limitation:** `wait` applies only to the objects selected at execution time and the watched condition; if Pods are replaced later, an earlier wait does not guarantee continued health. For managed workloads, `rollout status` plus monitoring `Deployment.status`/SLOs is more reliable for confirming rollouts.

### 11.4. Filtering does not replace authorization and operational safety

Never treat label selectors as a security boundary. A Service selects Pods via labels; RBAC governs API access, while NetworkPolicies/networking govern traffic paths. These solve separate problems.

In multi-cluster setups or CI/CD, specify `--context` and `--namespace` explicitly on state-changing commands. Before running destructive actions on a label-selected set, **list the exact matching objects** and check controller/finalizer behavior; deleting Deployment-managed Pods usually causes them to be recreated.

## 12. Self-check questions

**1. Why can `kubectl get pods -l 'environment!=production'` return Pods without an `environment` label?**  
Because inequality in a label selector also matches when the key is absent. If the key must exist, use `environment,environment!=production`.

**2. You need Pods scheduled on node `worker-3`. Is `-l spec.nodeName=worker-3` right?**  
No. `spec.nodeName` is a field, so use `--field-selector='spec.nodeName=worker-3'`.

**3. Why does `kubectl get pods --field-selector=status.phase=Running` still include Pods whose apps are not ready?**  
`status.phase` only reflects Pod phase; containers may still be unready or failing probes. Inspect conditions, `containerStatuses`, and workload status.

**4. A Service has selector `app=web` but no metadata label `app=web`. Does `kubectl get services -l app=web` find it?**  
Not based on `spec.selector`. `-l` filters **the Service's `metadata.labels`**, not the selector the Service uses to match Pods.

**5. `-o jsonpath='{.items[*].metadata.name}'` prints no newlines between names. How do you fix it?**  
Use `{range .items[*]}{.metadata.name}{"\n"}{end}` or switch to `custom-columns`.

**6. The API server errors because `spec.containers[0].image` is not supported in field selectors. Can you still view images?**  
Yes. Use `-o custom-columns='NAME:.metadata.name,IMAGES:.spec.containers[*].image'` or JSONPath on Pods.

**7. When should you use `-o json` instead of `custom-columns`?**  
When automation needs full structured data, predictable handling of missing fields, or deeply nested fields. `custom-columns` is convenient for reading; JSON fits parsers better.

## 13. Command summary and references

| Need | Command pattern |
| --- | --- |
| Select by label | `kubectl -n <NS> get pods -l app=web` |
| Select multiple values | `kubectl -n <NS> get pods -l 'env in (prod,staging)'` |
| Select by field | `kubectl -n <NS> get pods --field-selector=status.phase=Pending` |
| Combine label + field | `kubectl -n <NS> get pods -l app=web --field-selector=status.phase=Running` |
| Print labels | `kubectl -n <NS> get pods --show-labels` |
| Print label columns | `kubectl -n <NS> get pods -L app -L env` |
| Print names with JSONPath | `kubectl -n <NS> get pods -o jsonpath='{.items[*].metadata.name}'` |
| Print custom table | `kubectl -n <NS> get pods -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName'` |
| Sort by creation time | `kubectl -n <NS> get pods --sort-by=.metadata.creationTimestamp` |
| Verify context | `kubectl config current-context` |

Official docs for checking syntax and limits:

- [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — labels, operators, and set-based selectors.
- [Field Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/field-selectors/) — supported fields and per-resource limits.
- [JSONPath Support](https://kubernetes.io/docs/reference/kubectl/jsonpath/) — JSONPath syntax in `kubectl`, `range`, filters, escaping, and limits.
- [kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/) — `--selector`, `--field-selector`, `-o` formats, `custom-columns`, and `--sort-by`.
- [Configure Access to Multiple Clusters](https://kubernetes.io/docs/tasks/access-application-cluster/configure-access-multiple-clusters/) — context/kubeconfig across multiple clusters.

**Key takeaway:** first choose the right **cluster and namespace**, use **label/field selectors** to narrow matching objects, then use **JSONPath/custom-columns** to extract the exact fields needed. In Kubernetes, any `get` output is a point-in-time observation; concluding a workload is healthy requires combining desired state, conditions, events, and controller status rather than glancing at a single status column.
