# Invalid Selector Updates and the Risk of Overlapping Selectors

In Kubernetes, **Deployments** and **ReplicaSets** use **label selectors** to determine which objects fall under their management scope. The selector is a critical part of *desired state*: it decides which set of Pods the controller should maintain. Choosing the wrong selector leads to two distinct failure modes:

1. **Requests rejected by the API server** when creating a Deployment whose selector does not match its Pod template, or when attempting to modify **`spec.selector`** on an existing Deployment.
2. **API-valid yet operationally dangerous configurations** when selectors of independent controllers overlap. Kubernetes generally does not prevent all cross-object overlaps; overlapping selectors can cause adoption conflicts over unowned objects, unexpected replica counts, or cause Services, PDBs, and other tools to pick the wrong Pods.

This lesson belongs to the **ReplicaSets and Deployments** chapter in **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It ties Kubernetes orchestration across Pods, Deployments, and Services to networking, scheduling, storage, RBAC, and autoscaling. The goal is not merely fixing YAML syntax, but ensuring safe rollouts, monitoring, and workload changes under the **desired state** model.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the **Deployment → ReplicaSet → Pod** relationship, selectors, Pod templates, and **`ownerReferences`**.
- Write and read **`matchLabels`** and **`matchExpressions`**, and determine which Pods a selector can match.
- Explain why **`Deployment.spec.selector`** in the **`apps/v1`** API is **immutable** after creation and why the Pod template must match that selector.
- Distinguish **invalid selectors** from **valid but overlapping selectors**, and understand the limits of API validation.
- Identify how selectors impact ReplicaSet adoption, Service routing, EndpointSlices, HPA, PDBs, and rolling updates.
- Migrate to a new selector via **new Deployment + readiness verification + controlled Service cutover**, rather than trying to mutate the old Deployment's selector.
- Practice using **`kubectl diff`**, **`--dry-run=server`**, labels, `ownerReferences`, and EndpointSlices to verify before and after changes.

## 2. Deployment, ReplicaSet, and Pod Mechanics

A Deployment declares the desired state of a replicated workload. The Deployment controller creates and manages **ReplicaSets**; each ReplicaSet controller creates and maintains **Pods**. Changing the **Pod template** causes the Deployment to create a new ReplicaSet for a rollout.

~~~mermaid
flowchart TD
    D["Deployment: web"] -->|ownerReferences| R1["ReplicaSet: web-v1"]
    D -->|ownerReferences| R2["ReplicaSet: web-v2"]
    R1 -->|ownerReferences| P1["Pod v1 - A"]
    R1 -->|ownerReferences| P2["Pod v1 - B"]
    R2 -->|ownerReferences| P3["Pod v2 - C"]
    R2 -->|ownerReferences| P4["Pod v2 - D"]
    S["Service: web"] -->|selects by Pod labels| P1
    S -->|selects by Pod labels| P2
    S -->|selects by Pod labels| P3
    S -->|selects by Pod labels| P4
~~~

This conceptual diagram illustrates a rolling update in progress. Old and new ReplicaSets can coexist temporarily depending on rollout strategy, readiness, and revision history.

Three easily confused concepts:

| Component | Role | Proof of ownership? |
| --- | --- | --- |
| Pod **`metadata.labels`** | Categorizes Pods for conditional selection | **No**; Pods with different owners can share labels |
| Deployment/ReplicaSet **`spec.selector`** | Defines the scope of objects the controller cares about | **A selection filter, not sole ownership** |
| **`metadata.ownerReferences`** | Links Pod to ReplicaSet and ReplicaSet to Deployment, including owner UID | **Yes**, this is the ownership link used by controllers and the garbage collector |

A Pod carrying label **app=web** does not automatically become a child of Deployment **web**. Controllers check both the selector and ownership links. This explains why overlapping selectors carry latent risk even when two ReplicaSets currently own separate Pods.

### 2.1. Deployment/ReplicaSet Selectors Differ from Service Selectors

- **`Deployment.spec.selector`** uses a **`LabelSelector`** supporting both **`matchLabels`** and **`matchExpressions`**.
- **`ReplicaSet.spec.selector`** is also a `LabelSelector`; the ReplicaSet controller manages matching Pods per ownership rules.
- **`Service.spec.selector`** is an **equality** key/value map and does not support `matchExpressions`.
- A **Service** finds backend Pods by labels within its namespace; Pods do not need to belong to a specific Deployment.

Thus, two independent Deployments sharing **app=web** might run fine at the controller level, yet a Service selecting **app=web** would send traffic to **both Pod groups**, even if the second group is a worker or test build.

## 3. Selector Syntax and Required Conditions

Valid Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront-api
  namespace: staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
      app.kubernetes.io/instance: checkout-staging
      app.kubernetes.io/component: api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
        app.kubernetes.io/instance: checkout-staging
        app.kubernetes.io/component: api
        app.kubernetes.io/version: "1.4.0"
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - containerPort: 80
~~~

Here, **`spec.template.metadata.labels`** includes all three labels required by **`spec.selector.matchLabels`**. The extra **`app.kubernetes.io/version`** label causes no error because the selector does not require Pods to have *only* those three labels.

### 3.1. matchLabels and matchExpressions

**`matchLabels`** expresses equality checks combined with **AND**.

~~~yaml
selector:
  matchLabels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/component: api
~~~

**`matchExpressions`** supports `In`, `NotIn`, `Exists`, and `DoesNotExist`:

~~~yaml
selector:
  matchLabels:
    app.kubernetes.io/name: storefront
  matchExpressions:
    - key: app.kubernetes.io/component
      operator: In
      values: ["api", "gateway"]
    - key: environment
      operator: NotIn
      values: ["production"]
~~~

Expressions combine via **AND**; within an `In` condition, values in the list act as **OR** for that key. Note:

- **`NotIn`** also matches objects **lacking that key**.
- **`DoesNotExist`** matches objects missing that key; adding the label later can eject a Pod from the selection set.
- An **`apps/v1`** Deployment selector must be valid and **non-empty**.
- You cannot satisfy a self-contradictory selector in a Pod template, such as requiring the same key to equal both **api** and **worker**.

A safe design relies on stable keys such as **`app.kubernetes.io/name`**, **`app.kubernetes.io/instance`**, and **`app.kubernetes.io/component`**. Not every key is needed everywhere; the point is keeping selectors narrow enough to isolate independent workloads and stable across rollouts.

### 3.2. Selector and Pod Template Must Match

Example **invalid** at Deployment creation time:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invalid-api
  namespace: staging
spec:
  replicas: 1
  selector:
    matchLabels:
      app: storefront
      component: api
  template:
    metadata:
      labels:
        app: storefront
        component: worker
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
~~~

The selector requires **component=api**, whereas the Pod template declares **component=worker**. The API server rejects it because the selector fails to match the template labels; a Deployment will not be created and auto-rewrite Pod labels to fit.

**Note:** Labels in the **Deployment's own `metadata.labels`** do not substitute for **`spec.template.metadata.labels`**. Matching is validated against the Pod template, not the Deployment object's name or labels.

## 4. Why Is Deployment `spec.selector` Immutable?

In the **`apps/v1`** API, **`Deployment.spec.selector`** is **immutable after object creation**. Immutability protects management boundaries: if a controller is responsible for maintaining Pods matching set **A**, allowing it to suddenly switch to set **B** could orphan old Pods or interfere with another controller's group.

Initial example:

~~~yaml
spec:
  selector:
    matchLabels:
      app: storefront
      track: blue
  template:
    metadata:
      labels:
        app: storefront
        track: blue
~~~

Once the Deployment exists, attempting to update both selector and Pod template to:

~~~yaml
spec:
  selector:
    matchLabels:
      app: storefront
      track: green
  template:
    metadata:
      labels:
        app: storefront
        track: green
~~~

Even though the **new selector matches the new Pod template**, updating **`Deployment.spec.selector`** is rejected because the field is immutable. Typical error:

~~~text
Deployment.apps "storefront" is invalid:
  spec.selector: Invalid value: ... field is immutable
~~~

Exact wording, field paths, and error codes depend on the API server and `kubectl`. Schema or immutability violations normally return **422 Unprocessable Entity**, though you should read the full error message rather than guessing from a status code.

### 4.1. What Can Still Be Updated?

On an existing Deployment, you can generally edit:

- **`spec.replicas`** to scale replica counts.
- **`spec.template.spec.containers[*].image`**, env, resources, commands, or other Pod template fields; template edits trigger rollouts.
- **`spec.template.metadata.labels/annotations`**, provided the **existing selector still matches** required labels.
- **`spec.strategy`** and other mutable Deployment fields permitted by the API.
- **`metadata.labels/annotations`** on the Deployment itself, per API/policy constraints.

You **cannot** transform an existing selector into a different selector by editing it alongside the template. To change extra non-selector labels, edit the Pod template and roll out—while checking impacts on Services, NetworkPolicies, and monitoring.

### 4.2. Why Not Use `--force` to Push Through?

Commands like **`kubectl replace --force`** actually **delete and recreate** the object rather than making an immutable field mutable. Consequences include:

- The Deployment receives a **new UID**, altering ownership links and revision history.
- Child resources/Pods may be deleted or recreated per propagation policy.
- Traffic disruption, replica drops, or impacts on HPA/PDB.
- Special risks with PVCs, stateful apps, finalizers, or external automation.

Never use uncontrolled delete/recreate in production to "bypass" immutability errors. Plan a proper **workload migration** when selector boundaries must change.

## 5. Overlapping Selectors: API-Valid Does Not Mean Safe

Consider two Deployments in the same namespace:

~~~text
Deployment A: selector app=storefront
Deployment B: selector app=storefront,component=worker
~~~

A Pod with:

~~~yaml
metadata:
  labels:
    app: storefront
    component: worker
~~~

**matches both A and B as label selector expressions**. The API server accepts each Deployment individually because each selector is valid and matches its own Pod template. Kubernetes **does not enforce a general validation rule requiring every Deployment in a namespace to have disjoint selectors**.

Distinguish two classes of consequences:

1. **Ownership / controllers:** a Pod that already has a valid **controller `ownerReference`** is generally not stolen by another controller. However, **unowned (orphan)** Pods or ReplicaSets can be adopted by a matching controller, yielding unpredictable counts when selectors overlap.
2. **Label selection by other resources:** Services, PDBs, NetworkPolicies, and **`kubectl -l`** queries can select **Pods from both A and B**, ignoring `ownerReferences`. This is the most common and visible failure mode.

Thus, **overlapping selectors do not mean two Deployments constantly steal already-owned Pods from each other**. Risk depends on context: whether orphan objects exist, existing `ownerReferences`, selector specifics, and consumer resources.

~~~mermaid
flowchart TD
    A["Deployment A: app=storefront"] -->|Matches labels| PA["Pod API"]
    A -. "Also matches" .-> PW["Pod worker"]
    B["Deployment B: app=storefront, component=worker"] -->|Matches labels| PW
    SA["Service API: app=storefront"] -->|May wrongly select| PW
    SA -->|Selects| PA
    O["ownerReferences"] -->|Determines actual controller owner| PA
    O -->|Determines actual controller owner| PW
~~~

### 5.1. Scenario 1 — Two ReplicaSets with Overlapping Selectors

A ReplicaSet observes selector-matching Pods and adopts eligible Pods per ownership rules. If an orphan Pod matches multiple ReplicaSets, adoption races can occur. Replica counts counted toward desired replicas, creation/deletion decisions, and ownership links can behave unexpectedly.

**Practice:** never design two independent ReplicaSets targeting a Pod set that could contain orphans. Let Deployment manage its own ReplicaSets, and never edit `ownerReferences` manually to "transfer" a Pod.

### 5.2. Scenario 2 — Two Deployments with Valid Identical Selectors

Example:

~~~yaml
# Deployment alpha
spec:
  selector:
    matchLabels:
      app: shared
  template:
    metadata:
      labels:
        app: shared
~~~

And:

~~~yaml
# Deployment beta
spec:
  selector:
    matchLabels:
      app: shared
  template:
    metadata:
      labels:
        app: shared
~~~

These two snippets only show the selector/template sections; real Deployments need full required fields. Each is individually valid yet represents an **unsafe design** for two independent controllers in the same namespace.

Kubernetes uses `ownerReferences` to limit stealing owned Pods; that is **not an excuse to accept overlapping selectors**. Risks include adoption contention on orphans, automation or operators querying the wrong Pods, and confusion during incident response.

### 5.3. Scenario 3 — Service Accidentally Selecting Two Releases

A Service selects:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: storefront
~~~

The namespace has two Deployments:

~~~text
storefront-blue:  name=storefront, track=blue
storefront-green: name=storefront, track=green
~~~

The Service selects **both blue and green** if Pods match the selector and endpoint conditions. That may be intentional during a basic canary, yet dangerous if green is experimental, schema-incompatible, or meant to be isolated.

To select only blue:

~~~yaml
spec:
  selector:
    app.kubernetes.io/name: storefront
    training.example.com/track: blue
~~~

**`Service.spec.selector` is mutable** for routine selector updates, unlike **`Deployment.spec.selector`**. You can switch the Service from blue to green once green Pods are Ready and approved, rather than trying to mutate Deployment selectors.

### 5.4. Scenario 4 — PDBs and NetworkPolicies Are Also Affected

A **PodDisruptionBudget** with an overly broad selector can fold worker Pods or another release into the voluntary disruption budget. A **NetworkPolicy** with an overly broad `podSelector` can protect the wrong Pods or allow/block the wrong traffic.

Specifically:

- **`NetworkPolicy.spec.podSelector: {}`** selects every Pod in the namespace.
- **`Service.spec.selector: {}`** or omitting a selector does not automatically select all Pods.
- In **`policy/v1` PodDisruptionBudget**, an empty selector can select all Pods in the namespace, differing from certain older API versions.

Empty-selector semantics and scope must be verified per **kind and API version**, never assumed from another manifest.

## 6. `pod-template-hash` and Why Not to Manually Edit Controller-Managed Labels

When creating a ReplicaSet for a Pod template, the Deployment controller adds the **`pod-template-hash`** label to differentiate revisions. ReplicaSets under the same Deployment share its base selector plus a hash-specific constraint.

Conceptual example:

~~~text
Deployment web selector: app=web

Old revision ReplicaSet selector:
  app=web, pod-template-hash=aaa

New revision ReplicaSet selector:
  app=web, pod-template-hash=bbb
~~~

This allows ReplicaSets of the **same Deployment** to manage distinct Pods across revisions. Still, it does not make overlapping selectors across two independent Deployments safe.

**Do not hardcode `pod-template-hash` in a Service selector**, unless implementing tightly controlled revision routing. The hash changes whenever the Pod template changes; a Service pinned to an old hash will miss new Pods on the next rolling update.

Never manually edit hash labels on Deployment-managed Pods. Update **`spec.template`** via standard workflows and observe old/new ReplicaSets.

## 7. Designing Labels to Prevent Overlap

A practical label set:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/instance: checkout-staging
    app.kubernetes.io/component: api
    training.example.com/track: blue
    environment: staging
~~~

| Label | Role | Include in selector? |
| --- | --- | --- |
| **`app.kubernetes.io/name`** | Application name | Almost always, though alone it may be too broad |
| **`app.kubernetes.io/instance`** | Release/deployment instance | When multiple releases share a namespace |
| **`app.kubernetes.io/component`** | Role: api, worker, cache, etc. | When an app has multiple Pod types |
| **`training.example.com/track`** | Distinguishes blue/green in lab | When two non-overlapping Pod groups are needed |
| **`environment`** | Environment grouping | When not relying solely on namespaces |
| **`app.kubernetes.io/version`** | Application binary version | Caution: value changes across rollouts |

Never put **`version`** or hash labels into a Deployment's required selector if you plan to update that label in future Pod templates: Deployment selectors are immutable and new Pod templates must still satisfy the old selector. Use **stable** labels for controller scope and keep mutable version labels outside the selector.

### 7.1. Is a Narrower Selector Always Better?

Not completely. A selector must be **narrow enough to exclude unrelated workloads**, yet **not so narrow that it breaks valid rollouts**.

Examples:

- **`app=storefront`**: likely too broad if both api and worker share it.
- **`app=storefront,component=api,instance=checkout-staging`**: usually right for identifying a specific API release.
- Adding **`version=1.4.0`** to Deployment selector: causes problems when upgrading to `1.5.0`.
- Adding **`pod-template-hash=aaa`** to Service selector: loses new Pods after the next rollout.

Best practice is identifying **attributes invariant over a Deployment's lifetime**. Per-release attributes belong on templates or release tracking, not baked into immutable selectors.

## 8. Fixing an Invalid/Overly Broad Selector: Choosing the Right Strategy

When you discover an existing Deployment's selector is too broad or unsuitable, distinguish three options.

### 8.1. Adding labels outside the selector: can update Pod template

If an existing Deployment has:

~~~yaml
selector:
  matchLabels:
    app: storefront
    component: api
~~~

You can add **`training.example.com/track: blue`** to **`spec.template.metadata.labels`** while preserving the required **`app=storefront`** and **`component=api`**. This modifies the Pod template, triggers a rollout, and keeps the old Deployment selector.

However, this **does not fix an overly broad Deployment selector**. The Deployment still selects **`app=storefront,component=api`**; adding a label to Pods does not narrow the Deployment's selector.

### 8.2. To change `spec.selector` itself: create a new Deployment

When selection criteria must change—for instance from:

~~~yaml
matchLabels:
  app: storefront
~~~

to:

~~~yaml
matchLabels:
  app: storefront
  component: api
  training.example.com/track: green
~~~

create a **new Deployment** with a **distinct name**, valid selector, and matching Pod template. After new Pods are Ready and verified, cut over the Service or routing cleanly, then scale down or delete the old workload per policy.

Creating a new Deployment avoids attempting immutable updates on the old Deployment. It also enables rollback by temporarily keeping the old Deployment running, capacity and data compatibility permitting.

### 8.3. Delete and recreate with the same name: only when explicitly planned

At the API level, deleting the old Deployment and creating one with a new selector under the same name creates **a brand-new object with a new UID**. It is not an in-place update.

Risks to weigh:

- Loss of old ReplicaSets/Pods or a window with insufficient backends.
- Disruptions to other controllers, HPAs, or automation referencing that name.
- Changed `ownerReferences` and loss of revision history.
- Storage, networking, quota, capacity, and readiness delays lengthening downtime.

Typically, **new Deployment + traffic cutover** is far clearer and safer than force replacement. Never edit Pod/ReplicaSet `ownerReferences` to "reparent" them to a new Deployment without a very specific technical plan.

## 9. Safe Blue/Green Migration Workflow

Suppose you want to isolate API versions by **`track`** so the old Deployment cannot match Pods from the new release.

~~~mermaid
flowchart LR
    A["Deployment blue: track=blue"] --> P1["Pods blue"]
    B["Deployment green: track=green"] --> P2["Pods green"]
    S["Service: selector track=blue"] --> P1
    G["Test green independently"] --> P2
    P2 --> C{"Ready, compatible, and approved?"}
    C -->|Yes| X["Update Service selector to green"]
    C -->|No| Y["Keep Service on blue; fix green"]
    X --> P2
~~~

### Step 1 — Confirm current state

~~~bash
kubectl config current-context
kubectl -n staging get deployments,replicasets,pods --show-labels
kubectl -n staging get service storefront-api -o yaml
kubectl -n staging get endpointslices \
  -l 'kubernetes.io/service-name=storefront-api' -o yaml
~~~

Record current selectors, Pod `ownerReferences`, image versions, requests/limits, replicas, availability, and manifest owners (GitOps, Helm, operator).

### Step 2 — Create the new Deployment with a disjoint selector

The new Deployment's selector must match its own Pod template and must not overlap the old Deployment's selector if complete isolation is desired. **Simply adding `track` to green is insufficient** if blue's selector remains broad enough to match green Pods; evaluate the intersection of both selectors.

If blue selects **`app=storefront`**, any green Pod carrying **`app=storefront`** still matches blue's selector even with its own `track` label. To achieve truly disjoint selectors, you can:

- Create new Deployments for both **`blue-v2`** and **`green-v2`** with explicit `track` selectors and migrate gradually per plan.
- Separate namespaces if deployment architecture and routing allow.
- Temporarily use a completely distinct `app` label during migration, then standardize label conventions.
- Verify Pods belong to the right owners and audit any broad Service/PDB/NetworkPolicy selectors.

Never claim overlap is eliminated merely because you added a label to the new Deployment.

### Step 3 — Verify the new Pod group independently

~~~bash
kubectl -n staging get pods \
  -l 'app.kubernetes.io/name=storefront,training.example.com/track=green' \
  -o wide
kubectl -n staging describe deployment storefront-green
kubectl -n staging get events --sort-by=.metadata.creationTimestamp
~~~

Check Pod readiness, logs, metrics, and test via a preview Service or controlled test route.

### Step 4 — Switch the Service once ready

The Service selector can generally be updated to shift backends. Verify:

- Green Pods are Ready and ports match.
- Long-lived requests or open connections conform to shutdown policies.
- Background jobs, schemas, caches, and external resources are compatible.
- A rollback path back to blue exists, with blue retaining enough replicas if needed.
- DNS/Ingress/NetworkPolicies align with the new traffic path.

Updating a Service selector does not guarantee long-lived connections switch destinations instantaneously; account for dataplane, connection tracking, and draining.

### Step 5 — Controlled cleanup

Scale down or delete the old Deployment only once traffic and metrics stabilize and you have accounted for rollback windows, PDBs, quotas, PVCs, and referencing controllers.

## 10. Safe Lab: Immutable Selectors, Disjoint Blue/Green, and Service Cutover

This lab **avoids creating two Deployments with overlapping selectors** to prevent real contention. Instead, we create disjoint blue and green Deployments, test editing blue's selector **via server dry-run** to observe validation rejection, and then switch the Service from blue to green via controlled manifests.

**Prerequisites:** test cluster, `kubectl` pointed to the right context, permissions to create namespaces/Deployments/Services or an assigned lab namespace. The example image is **`nginx:1.27.5`**; nodes must pull it and run it cleanly.

### Step 1 — Verify context, create namespace

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace selector-overlap-lab
kubectl auth can-i create deployments -n selector-overlap-lab
kubectl auth can-i create services -n selector-overlap-lab
~~~

If the namespace already exists, verify it belongs to your lab. If lacking namespace-creation permissions, use your assigned test namespace and update all **`metadata.namespace`** and **`-n`** flags accordingly. Never overwrite someone else's workload.

### Step 2 — Declare initial blue Deployment and Service

Save **`blue-and-service.yaml`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-blue
  namespace: selector-overlap-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: selector-demo
      training.example.com/track: blue
  template:
    metadata:
      labels:
        app.kubernetes.io/name: selector-demo
        training.example.com/track: blue
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: selector-overlap-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: selector-demo
    training.example.com/track: blue
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Create via API server:

~~~bash
kubectl apply --dry-run=server -f blue-and-service.yaml
kubectl apply -f blue-and-service.yaml
kubectl -n selector-overlap-lab rollout status deployment/demo-blue --timeout=120s
kubectl -n selector-overlap-lab get pods --show-labels
~~~

**`--dry-run=server`** checks admission/validation without persisting objects, yet does not start containers or prove images will pull.

### Step 3 — Attempt to edit the existing Deployment's selector (dry-run only)

Save **`blue-invalid-update.yaml`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-blue
  namespace: selector-overlap-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: selector-demo
      training.example.com/track: changed
  template:
    metadata:
      labels:
        app.kubernetes.io/name: selector-demo
        training.example.com/track: changed
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
~~~

Run:

~~~bash
kubectl apply --dry-run=server -f blue-invalid-update.yaml
~~~

**Expected:** API server rejects the change because **`spec.selector`** is immutable. Even though the template in this file matches the new selector, the existing Deployment was created with **`training.example.com/track=blue`**. If the cluster reports a different error first (such as missing permissions), resolve that prerequisite to verify immutability; do not force-apply it live to "test."

Confirm the live Deployment still uses blue:

~~~bash
kubectl -n selector-overlap-lab get deployment demo-blue \
  -o jsonpath='{.spec.selector.matchLabels}{"\n"}'
~~~

### Step 4 — Create green Deployment with its own selector

Save **`green.yaml`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-green
  namespace: selector-overlap-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: selector-demo
      training.example.com/track: green
  template:
    metadata:
      labels:
        app.kubernetes.io/name: selector-demo
        training.example.com/track: green
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
~~~

~~~bash
kubectl apply --dry-run=server -f green.yaml
kubectl apply -f green.yaml
kubectl -n selector-overlap-lab rollout status deployment/demo-green --timeout=120s
kubectl -n selector-overlap-lab get deployments,replicasets,pods --show-labels
~~~

Both lab Deployments have **disjoint** selectors because no single Pod can simultaneously carry **`training.example.com/track=blue`** and **`training.example.com/track=green`**.

### Step 5 — Check which Pod set each selector matches

~~~bash
kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo' --show-labels

kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo,training.example.com/track=blue' \
  -o wide

kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo,training.example.com/track=green' \
  -o wide
~~~

The first command returns **both blue and green**, simulating the risk of an overly broad Service selector. The next two return separate sets. If output disagrees with expectations, check Pod labels and rollout status before modifying the Service.

Inspect Pod `ownerReferences` if needed:

~~~bash
kubectl -n selector-overlap-lab get pods \
  -l 'app.kubernetes.io/name=selector-demo' -o yaml
~~~

Pods from the two ReplicaSets carry distinct controller `ownerReference` entries. Sharing a common name or **`app`** label does not give them the same owner.

### Step 6 — Inspect EndpointSlice before cutting over traffic

~~~bash
kubectl -n selector-overlap-lab get service demo-web -o yaml
kubectl -n selector-overlap-lab get endpointslices \
  -l 'kubernetes.io/service-name=demo-web' -o yaml
~~~

The Service should currently select **blue**. Check **`endpoints[*].targetRef.name`** and **`conditions.ready`**. Unready endpoints are not sufficient to switch traffic; wait until green meets availability criteria.

### Step 7 — Switch Service to green via manifest

Save **`service-green.yaml`**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: selector-overlap-lab
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: selector-demo
    training.example.com/track: green
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Preview and apply:

~~~bash
kubectl diff -f service-green.yaml
kubectl apply --dry-run=server -f service-green.yaml
kubectl apply -f service-green.yaml
~~~

**`kubectl diff`** may exit with **`1`** when differences exist—not an apply error. Updating **`Service.spec.selector`** is valid under standard API/policy rules, unlike modifying **`Deployment.spec.selector`**.

Verify:

~~~bash
kubectl -n selector-overlap-lab get service demo-web -o yaml
kubectl -n selector-overlap-lab get endpointslices \
  -l 'kubernetes.io/service-name=demo-web' -o yaml
kubectl -n selector-overlap-lab get pods \
  -l 'training.example.com/track=green' -o wide
~~~

Expected: EndpointSlice updates to reflect green Pods once the controller observes the change. Previously established connections may not switch instantly; this lab checks intended selection/routing rather than proving synchronous rerouting of active sockets.

### Step 8 — Roll back the Service if needed

If green fails, you could reapply the **Service from `blue-and-service.yaml`**, except that file also includes Deployment blue. To avoid touching the Deployment inadvertently, maintain **a separate manifest strictly for the blue Service** with `track=blue` before operating in production.

In the lab, if the blue Deployment manifest is unchanged and verified, you can run:

~~~bash
kubectl apply --dry-run=server -f blue-and-service.yaml
kubectl apply -f blue-and-service.yaml
kubectl -n selector-overlap-lab get service demo-web -o yaml
~~~

In production, rollback depends on test results, Ready blue Pods, data compatibility, and approved change control.

### Step 9 — Clean up resources

Delete only the lab resources you created:

~~~bash
kubectl -n selector-overlap-lab delete service demo-web --ignore-not-found
kubectl -n selector-overlap-lab delete deployment demo-blue --ignore-not-found
kubectl -n selector-overlap-lab delete deployment demo-green --ignore-not-found
~~~

Only delete the namespace if you created it exclusively and confirmed no one else's resources reside inside. Never run **`blue-invalid-update.yaml`** without dry-run in production.

## 11. Verifying Selectors and Ownership with kubectl

A short pre-edit workflow before modifying manifests:

### 11.1. Confirm context, resource, namespace

~~~bash
kubectl config current-context
kubectl -n staging get deployments -o wide
kubectl -n staging get replicasets,pods --show-labels
kubectl -n staging get services -o wide
~~~

Identically named Pods or Deployments in two namespaces are separate resources. Never rely on a default context namespace when updating production without verifying context.

### 11.2. Read selector and Pod template

~~~bash
kubectl -n staging get deployment storefront-api -o yaml
kubectl -n staging get deployment storefront-api \
  -o jsonpath='{.spec.selector}{"\n"}'
~~~

Compare the selector against **`spec.template.metadata.labels`** and other Deployments in the same namespace. Never use **`kubectl get deployments -l app=...`** to infer Pod selectors: that filters **Deployment object `metadata.labels`**, not **`spec.selector`**.

### 11.3. Query the actual Pod set

~~~bash
kubectl -n staging get pods -l 'app.kubernetes.io/name=storefront' \
  --show-labels
kubectl -n staging get pods \
  -l 'app.kubernetes.io/name=storefront,app.kubernetes.io/component=api' \
  -o wide
~~~

Compare against expected design. Having the right replica count while mixing Pods with wrong roles is still a defect.

### 11.4. Read ownerReferences and UIDs

~~~bash
kubectl -n staging get pod <pod-name> -o yaml
kubectl -n staging get replicaset <replicaset-name> -o yaml
~~~

Look for:

- **`metadata.uid`** of the Pod/ReplicaSet.
- **`metadata.ownerReferences`** and **`controller: true`** flag if present.
- **`metadata.labels`**, especially `app`, `instance`, `component`, `track`, and `pod-template-hash`.
- **`metadata.deletionTimestamp`** if an object is terminating.

Never manually edit **`ownerReferences`** just to resolve selector conflicts without understanding garbage-collection consequences.

### 11.5. Check rollout conditions and EndpointSlices

~~~bash
kubectl -n staging rollout status deployment/storefront-api --timeout=180s
kubectl -n staging describe deployment storefront-api
kubectl -n staging get endpointslices \
  -l 'kubernetes.io/service-name=storefront-api' -o yaml
kubectl -n staging get events --sort-by=.metadata.creationTimestamp
~~~

A Deployment reporting **`Available=True`** does not prove the Service points to the right Pod group. Verify Service selector, EndpointSlices, and readiness together.

## 12. Notes on RBAC, GitOps, and Server-Side Apply

**Immutable selectors are not a permissions problem.** When the API server rejects an immutable field edit, adding RBAC permissions or changing **`--field-manager`** will not make the selector mutable. By contrast, **`403 Forbidden`** is an authorization/policy issue requiring separate resolution.

**Server-Side Apply (SSA)** tracks field ownership in **`metadata.managedFields`**. It reveals which actor manages selector, template, or metadata, without bypassing immutable validation.

~~~bash
kubectl -n staging get deployment storefront-api -o yaml --show-managed-fields
kubectl auth can-i patch deployments -n staging
kubectl diff --server-side --field-manager=gitops -f deployment.yaml
kubectl apply --server-side --dry-run=server \
  --field-manager=gitops -f deployment.yaml
~~~

When a selector is immutable, SSA's **`--force-conflicts`** can transfer field ownership where valid, yet **cannot permit editing a field forbidden by API validation**. Never use **`--force-conflicts`** or **`--force`** to circumvent rules.

When a Deployment is managed by GitOps, Helm, or an operator, out-of-band edits get reverted on sync. Edit source manifests, coordinate multi-Deployment/Service migrations cleanly, and observe real impacts.

## 13. HPA, Scheduling, PDBs, and Storage When Splitting Deployments

### 13.1. Autoscaling

**`HPA.spec.scaleTargetRef`** targets a specific workload by name and does not automatically switch to a new Deployment just because Pods share labels. During blue/green migration, ensure HPAs exist for blue and green appropriately.

If both Deployments retain high replica counts for fast rollback, account for combined capacity during overlap. HPA does not provision nodes of the right architecture or attachable volumes. Depending on setup, either configure the new HPA prior to cutover or hold static replicas during testing.

### 13.2. Scheduling and node resources

A green Deployment creates new Pods that must be placed by the scheduler per **`nodeSelector`/affinity, `taints`/tolerations, requests/limits**, and real capacity. Even a well-designed selector can leave rollouts Pending if capacity runs out.

Especially when targeting Linux ARM64, Windows, or GPU nodes, verify **image platform, runtime, CNI/CSI, PV topology**, and node capacity; Deployment selectors alone do not satisfy platform constraints.

### 13.3. PodDisruptionBudget and rollout strategy

A PDB selects Pods by label selector and governs certain **voluntary disruptions** via eviction. If a PDB accidentally selects both blue and green, disruption budgets misrepresent each group's availability. Also evaluate **Deployment `maxSurge`, `maxUnavailable`**, readiness, and Pod startup speed; never treat PDB as protecting every Deployment rolling update operation.

### 13.4. Storage and data

If an app attaches PersistentVolumeClaims or holds stateful data, running two Deployments concurrently can violate mount/access mode limits or cause multi-writer corruption. **Never run parallel blue/green on stateful workloads based solely on this nginx example.**

Review storage classes, PVC access modes, schema migrations, in-memory state, sessions, producer/consumer semantics, and concurrency safety before switching traffic or scaling down.

## 14. Diagnosing Common Errors

| Sign | Possible cause | Verification steps |
| --- | --- | --- |
| **`spec.selector: field is immutable`** | Trying to edit selector on an existing Deployment | Compare live `spec.selector` and manifest; create a new Deployment to change it |
| **`selector does not match template labels`** | Pod template missing or wrong required labels | Compare `spec.selector` with `spec.template.metadata.labels` |
| **`AlreadyExists`** when creating new Deployment | Name already taken in namespace | Check kind/namespace/name and UID; choose a distinct name |
| Two valid Deployments yet Pods/traffic look mixed | Overlapping selectors or overly broad Service selector | List Pods by label, inspect `ownerReferences` and Service selector |
| HPA scales wrong workload or misses new Deployment | `scaleTargetRef` still points to old workload | Check HPA and target workload |
| Service selects both blue and green | Selecting only shared `app` label | Add `track`/`instance` to Service selector per policy |
| Service loses all endpoints after cutover | Green Pods not Ready, wrong labels, port mismatch | Pod readiness, EndpointSlices, Service selector/`targetPort` |
| Deployment rollout fails to complete | Pod `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, failing readiness | `rollout status`, `describe` Deployment/Pod, events |
| Orphan ReplicaSets/Pods or strange counts | `ownerReferences` history, orphan cascade deletion, overlap | Inspect `ownerReferences`, controller events, desired replicas |
| PATCH returns **`403 Forbidden`** | RBAC or admission policy | Check context, identity, verb/resource/namespace |
| PATCH returns **`409 Conflict`** | Concurrent update or SSA ownership conflict | Check `resourceVersion`, `managedFields`, and full error |
| Manifest edits get reverted | GitOps/Helm/operator is primary desired-state source | Inspect reconciliation and update the proper source config |
| Blue/green both claiming a PVC fails | Mount/access mode or storage limits | Inspect PVC/PV, CSI events, topology, and writer design |

### 14.1. Distinguishing Three Easily Confused Failures

**Failure A — API rejects invalid selector**

The manifest proposes modifying the selector of an existing Deployment. Keep the existing selector or create a new Deployment. Do not repeatedly retry PATCH with differently formatted YAML expressing the same disallowed mutation.

**Failure B — API accepts yet controller behavior surprises**

Two Deployments each have valid selectors matching overlapping Pods. Inspect **`ownerReferences`**, labels, ReplicaSets, and Services; redesign controller boundaries. Never assume every Pod gets stolen across controllers, as Kubernetes enforces controller owner rules.

**Failure C — Controllers run cleanly yet Service receives wrong backends**

Deployments/ReplicaSets manage their own Pods cleanly while an overly broad Service selects both groups. The fix belongs in **`Service.spec.selector`**, readiness, EndpointSlices, and traffic migration—not necessarily `Deployment.spec.selector`.

## 15. Checklist Before Creating or Changing Controller Scope

Before applying a new selector, verify:

1. **Does the selector match the Pod template?** Check every `matchLabels`/`matchExpressions` entry, not just Deployment name.
2. **Is this CREATE or UPDATE?** On UPDATE of an existing Deployment, do not attempt to modify `spec.selector`.
3. **Does the selector overlap any other Deployment/ReplicaSet in the namespace?** Check existing and planned Pod labels.
4. **Could orphan Pods/ReplicaSets be adopted?** Check `ownerReferences` before cleaning up resources.
5. **Which Services, PDBs, and NetworkPolicies use these labels?** Check every consumer, not just one resource.
6. **Is `version` or `pod-template-hash` hardcoded?** Assess impact on future rollouts.
7. **Can old and new ReplicaSets safely coexist?** Check databases, sessions, PVCs, side effects, and capacity.
8. **Have `--dry-run=server` and `diff` been checked?** Resolve validation/admission errors before mutating live state.
9. **Are capacity, images, quotas, networking, and storage sufficient for new Pods?**
10. **Have readiness, EndpointSlices, SLOs, and rollback plans been verified?**
11. **Who owns desired state?** GitOps, Helm, operator, or human operator—prevent edits from being overwritten.
12. **When deleting old Deployments, have owners, finalizers, and garbage collection been checked?**

**Rule of thumb:** keep a Deployment's selector stable for the life of the object; ensure independent controllers have distinct selector boundaries; when selection scope must change, create a new object and migrate traffic safely rather than trying to mutate an immutable selector.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Changing selector together with Pod template is accepted." | `apps/v1` `Deployment.spec.selector` is immutable even if the new template matches. |
| "If the API accepts two Deployments, their selectors cannot overlap." | The API does not prevent all overlaps across independent controllers. |
| "Two controllers with overlapping selectors always steal each other's Pods." | `ownerReferences` protects owned Pods, though orphan adoption and shared consumers remain risks. |
| "Matching `app` labels mean the same owner." | Always check `metadata.ownerReferences` and UIDs. |
| "Adding `track=green` to new Pods fixes blue's overly broad selector." | Blue's selector stays unchanged and still matches green Pods. |
| "Service and Deployment selectors share the same update rules." | `Service.spec.selector` is generally mutable; `Deployment.spec.selector` is immutable. |
| "A Service selector must exactly equal the Deployment selector." | Services select backend Pods for routing needs; they should align cleanly without needing strict equality. |
| "A Service automatically selects Pods from the Deployment of the same name." | Services select by Pod labels, not Deployment ownership. |
| "`pod-template-hash` is a stable label across all rollouts." | The hash changes per template; avoid pinning normal routing to it long-term. |
| "`--force-conflicts` bypasses immutable validation." | SSA force resolves ownership conflicts, not schema/immutability rules. |
| "`kubectl replace --force` is just a stronger update." | It deletes and recreates objects, changing UIDs and disrupting workloads. |
| "Rollout success means traffic reaches the right Pods." | Verify Service selector, EndpointSlices, readiness, and real user traffic. |

## 17. Self-Check Questions

1. Why does an **`apps/v1`** Deployment forbid changing **`spec.selector`** after creation even if the new Pod template matches the new selector?
2. Do **`app=storefront`** and **`app=storefront,component=worker`** overlap? Which Pods match both?
3. Does Kubernetes automatically reject every pair of Deployments with overlapping selectors? Why shouldn't you rely on API validation to prove design safety?
4. How does **`ownerReferences`** differ from **`metadata.labels`** and **`spec.selector`**?
5. If a Pod already belongs to ReplicaSet A, will ReplicaSet B immediately steal it just because B's selector matches its labels? What happens with an orphan Pod?
6. Why is adding **`track=green`** to a new Pod template insufficient to isolate it from an existing Deployment selecting **`app=storefront`**?
7. When modifying a **Pod template** without changing the **Deployment selector**, which labels must stay intact for API acceptance?
8. When migrating to a green Deployment, what must be verified before updating the Service selector?
9. Why avoid using **`pod-template-hash`** in a Service selector for standard rolling-update workloads?
10. How can HPA and PDB be affected when running blue and green Deployments in the same namespace?
11. When **`field is immutable`** occurs, why are **`--force-conflicts`** or broader RBAC permissions ineffective?
12. A Deployment finishes rolling out yet the Service still has wrong endpoints. Which resources and fields do you inspect first?

**Takeaway:** **`Deployment.spec.selector` is the Deployment's immutable management boundary**; the Pod template must satisfy this boundary, and independent controllers should never overlap unintentionally. API validity alone does not prove Pod isolation. Verify **selectors + labels + `ownerReferences`**, then inspect **ReplicaSets, rollouts, Services, EndpointSlices, and readiness**. When selection scope must change, create a new Deployment, verify it first, and migrate traffic safely rather than fighting an immutable selector.
