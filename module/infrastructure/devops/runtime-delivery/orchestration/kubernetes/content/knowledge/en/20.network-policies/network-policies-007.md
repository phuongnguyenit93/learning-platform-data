# Distinguishing podSelector, namespaceSelector, and Combining Conditions

## 1. Problem: allowing the right group of Pods to reach an internal API

Suppose a Kubernetes cluster has an internal API named `inventory`. Operations wants this API to accept TCP connections only from **Pods with the frontend role belonging to approved namespaces**. Batch Pods in the same frontend namespace must not call the API, and a Pod also carrying `role=frontend` located in an unapproved namespace must not be allowed either.

It sounds simple, yet a single leading dash in YAML can completely change the policy:

- **`namespaceSelector` and `podSelector` in the same `from` element**: both conditions are combined with **AND** logic. The source Pod must both belong to the matching namespace and carry the matching Pod label.
- **`namespaceSelector` and `podSelector` in two different `from` elements**: both conditions are combined with **OR** logic. The policy can allow **all Pods** from the selected namespace **or** Pods with matching labels in the NetworkPolicy's namespace—much broader.

NetworkPolicy does not magically generate a firewall if the cluster lacks a network plugin enforcing it. Therefore, this lesson teaches not only syntax, but also how to **model the allowed Pod set**, verify with requests from different sources, and avoid trial-and-error security changes in production.

This lesson belongs to the **NetworkPolicy** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The topic connects networking, Pods, Services, namespaces/metadata, scheduling, RBAC, and safe operations; helping deploy, update, monitor, and troubleshoot Kubernetes according to **desired state**.

### Learning objectives

After this lesson, you can:

1. Distinguish a NetworkPolicy's top-level `spec.podSelector` from `podSelector` inside `ingress.from[]` or `egress.to[]`.
2. Recognize that `namespaceSelector` selects **Namespace objects**, not directly Deployment names or Deployment labels.
3. Write **AND** policies by placing both `namespaceSelector` and `podSelector` in **the same NetworkPolicyPeer**.
4. Point out precisely when multiple peers/rules create **OR**, and why empty selectors `{}` can open wide scopes.
5. Explain how `Ingress`/`Egress`, `policyTypes`, default deny, and additional NetworkPolicies interact.
6. Practice with four client sources across different namespaces/Pod labels to observe AND vs. OR differences, then revert the policy.
7. Diagnose blocked connections without disabling NetworkPolicy, opening cluster-wide permissions, or editing CNI/nodes in live environments.

## 2. Background model: which Pods does NetworkPolicy select to protect?

A `NetworkPolicy` resource lives in **one namespace**. The top-level `spec.podSelector` field determines **the target Pods of the policy within that same namespace**.

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-example
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress: []
```

This policy selects **Pods labeled `app=inventory` in namespace `apps`** and declares no ingress allow rules. On a cluster with a NetworkPolicy-enforcing CNI, it creates an **ingress-isolated** state for those Pods: new connections from normal sources to them will be blocked in the ingress direction, unless **another NetworkPolicy** selects the same Pods and allows that connection.

Pods with `app=inventory` in **other namespaces** are not selected by this resource simply for sharing the same label.

### 2.1. Three selector locations to distinguish

| YAML location | What does it select? | Scope to remember |
| --- | --- | --- |
| `spec.podSelector` | Pods **governed by the policy** | Only in the NetworkPolicy's namespace |
| `ingress[].from[].podSelector` | **Source** Pods evaluated for ingress | Without `namespaceSelector`: only in the NetworkPolicy's namespace |
| `egress[].to[].podSelector` | **Destination** Pods evaluated for egress | Without `namespaceSelector`: only in the NetworkPolicy's namespace |
| `ingress[].from[].namespaceSelector` | Namespaces of allowed sources | Selects Namespaces by **Namespace's `metadata.labels`** |
| `egress[].to[].namespaceSelector` | Namespaces of allowed destinations | Selects Namespaces by **Namespace's `metadata.labels`** |

**Question to ask before reading YAML:** is this selector describing *protected Pods*, *source Pods*, or *destination Pods*? The same `podSelector` name at two different levels plays different roles.

### 2.2. Selectors filter by labels, not resource names

Suppose a Namespace has:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-frontend
  labels:
    training.example.com/segment: approved
```

A Pod in that Namespace has:

```yaml
metadata:
  labels:
    role: frontend
    app: storefront
```

The two labels belong to **two different resources**:

- `training.example.com/segment: approved` on **Namespace.metadata.labels**;
- `role: frontend` on **Pod.metadata.labels**.

Labels in a Deployment's `metadata.labels` outside the Pod template **do not automatically become Pod labels**. For Pods created by a Deployment, check the Deployment's `spec.template.metadata.labels` or live labels via `kubectl get pods --show-labels`.

Standard Kubernetes NetworkPolicy is an **L3/L4 allowlist** based on declared selectors, ports, and protocols; it does not authenticate HTTP users, parse JWTs, or inspect URL paths.

## 3. AND logic: namespace and Pod must match simultaneously

To allow only `role=frontend` Pods from namespaces with `segment=approved` to call the inventory API, place both selectors inside **the same element** of the `from` list:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-only-approved-frontend
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

This is a complete resource for learning syntax. It only takes real effect if matching Namespaces/Pods exist and the CNI enforces NetworkPolicy. Names/labels here are illustrative and unrelated to any specific production environment.

### 3.1. Reading indentation level by level

```text
NetworkPolicy (namespace apps)
  spec.podSelector
    app=inventory                    ← protected destination Pods

  ingress[0]
    from[0]                          ← ONE peer
      namespaceSelector
        segment=approved             ← condition A
      podSelector
        role=frontend                ← condition B
    ports[0]
      TCP/8080                       ← port condition

Allowed if: target Pod is selected
  AND source namespace satisfies A
  AND source Pod satisfies B
  AND traffic matches TCP/8080.
```

Expressed as set notation:

\[
\text{Allowed sources} =
\{\text{Pods in namespaces with segment=approved}\}
\cap
\{\text{Pods with role=frontend}\}.
\]

Every source must belong to the **intersection** of both sets, not the union. Because `namespaceSelector` explicitly specifies namespaces, `podSelector` in **the same peer** is evaluated against Pods in the namespaces selected by that selector, **no longer limited by default to namespace `apps`**.

### 3.2. Truth table

| Source Pod's Namespace | Source Pod's label | Matches AND? |
| --- | --- | --- |
| `segment=approved` | `role=frontend` | **Yes** |
| `segment=approved` | `role=worker` | No |
| `segment=outsider` | `role=frontend` | No |
| `segment=outsider` | `role=worker` | No |
| Namespace containing NetworkPolicy, lacking `segment=approved` | `role=frontend` | No |

**Subtle point:** a source Pod residing in the **same namespace** as the target Pod does not create an automatic exemption. When a NetworkPolicy selects the target Pod for Ingress, same-namespace connections must also be allowed by a policy unless matching rules exist.

### 3.3. AND also applies inside each selector

A selector with multiple `matchLabels` must also match **all** key/value pairs:

```yaml
podSelector:
  matchLabels:
    role: frontend
    tier: web
```

The condition is `role=frontend AND tier=web`. Similarly, conditions in `matchExpressions` combine with `matchLabels` using AND logic:

```yaml
namespaceSelector:
  matchLabels:
    environment: staging
  matchExpressions:
    - key: team
      operator: In
      values: ["shop", "payments"]
```

The namespace must have `environment=staging` **and** `team` equal to one of the two values. `In` provides a choice of values within **one expression**, rather than turning the whole selector into OR.

## 4. OR logic: two `from` elements are two separate allow branches

Compare with a YAML very similar to the previous example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-or-example
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Here, `from` has **two elements**:

1. `from[0]` contains **only `namespaceSelector`**: allows **all Pods** in `segment=approved` namespaces.
2. `from[1]` contains **only `podSelector`**: allows `role=frontend` Pods **in namespace `apps`, where the NetworkPolicy is declared**.

Kubernetes treats elements in the `from` list as **OR**. Thus, the allowed set is:

\[
\text{Allowed sources} =
\{\text{all Pods in approved namespaces}\}
\cup
\{\text{role=frontend Pods in namespace apps}\}.
\]

A `role=worker` Pod in an approved namespace **is allowed** by the first branch, even without the `frontend` label. A `role=frontend` Pod in an `outsider` namespace **is not allowed** by the second branch: a standalone `podSelector` branch does not extend to other namespaces.

### 4.1. One dash changes the scope

**AND — same list element**

```yaml
from:
  - namespaceSelector:
      matchLabels:
        training.example.com/segment: approved
    podSelector:
      matchLabels:
        role: frontend
```

**OR — two list elements**

```yaml
from:
  - namespaceSelector:
      matchLabels:
        training.example.com/segment: approved
  - podSelector:
      matchLabels:
        role: frontend
```

**Do not read YAML only by looking for the keywords `namespaceSelector`/`podSelector` while ignoring indentation and `-` dashes.** This is one of the mistakes that can unexpectedly widen network permissions during NetworkPolicy reviews.

### 4.2. One rule, multiple peers, multiple rules

NetworkPolicy has three common combination levels:

| Structure | Combination | Example |
| --- | --- | --- |
| `namespaceSelector` + `podSelector` **in one peer** | **AND** | Approved namespace **and** frontend Pod |
| Multiple items in `ingress[].from[]` | **OR** | Source A **or** source B |
| Multiple items in `egress[].to[]` | **OR** | Destination A **or** destination B |
| Multiple items in `ingress[]` | **OR** across allow rules | Internal rule **or** monitoring rule |
| Multiple items in `egress[]` | **OR** across allow rules | API rule **or** DNS rule |
| `from` and `ports` of **one ingress rule** | Must both match, i.e., **AND** at rule level | Allowed source **and** TCP/8080 |
| Multiple `ports[]` in same rule | **OR** across ports/protocols | TCP/8080 **or** TCP/8443 |

All of these rules must be understood in terms of the traffic sets allowed by the policy, not traditional firewall evaluation order. Standard NetworkPolicy **has no explicit deny rules and no priority to let a deny rule override an allow rule**.

### 4.3. Policies selecting the same Pod are additive

If NetworkPolicy A allows frontend and NetworkPolicy B allows monitoring to the same inventory Pod, traffic matching **A or B** remains allowed. Creating an additional `ingress: []` policy after an allow policy exists **does not “revoke”** connections permitted by another policy.

In standard Kubernetes NetworkPolicy, the allowed set of policies selecting a Pod in a direction is the **union of allow rules**. To narrow scope, you must find **all NetworkPolicies** selecting the target Pod and edit/delete the overly permissive allow rules.

## 5. Empty selector `{}`, empty array `[]`, and default deny

Two YAML symbols look similar yet play very different roles:

- `{}` is an **empty selector**: matches **all** objects within the scope where the selector applies.
- `[]` is an **empty list**: contains no allow items/rules in that list.

### 5.1. Meaning of empty selector by position

| Position | Example | Effect |
| --- | --- | --- |
| `spec.podSelector: {}` | `podSelector: {}` at NetworkPolicy level | Selects **all Pods in the policy's namespace** as policy targets |
| `from[].podSelector: {}` | A peer with only `podSelector: {}` | Allows **all Pods in the same namespace as the NetworkPolicy** as sources |
| `to[].podSelector: {}` | A peer with only `podSelector: {}` | Allows **all Pods in the same namespace as the NetworkPolicy** as destinations |
| `from[].namespaceSelector: {}` | A peer with `namespaceSelector: {}` | Allows sources from **all Pods in all namespaces** |
| `to[].namespaceSelector: {}` | A peer with `namespaceSelector: {}` | Allows destinations in **all namespaces** |
| `namespaceSelector: {}` + specific `podSelector` in **same peer** | Combining two selectors | Allows **Pods matching `podSelector` in all namespaces** |

Example allowing `role=frontend` Pods in **any namespace**:

```yaml
ingress:
  - from:
      - namespaceSelector: {}
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

This is not “all Pods” but **all Pods with `role=frontend` in all namespaces**. If you remove `podSelector` and keep `namespaceSelector: {}`, the scope widens to **all Pods in all namespaces**.

### 5.2. Default deny ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: apps
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Because `podSelector: {}` selects all Pods in namespace `apps` and `ingress: []` has no allow rules, this policy makes those Pods **ingress-isolated**, excluding connections allowed by other NetworkPolicies.

**Do not confuse** with:

```yaml
ingress:
  - {}
```

An empty ingress rule essentially **places no restrictions on source and port**, opening all ingress within the direction governed by this rule. It is **not** default deny. Similarly, an overly broad peer `from: [{namespaceSelector: {}}]` can open all source namespaces.

### 5.3. Default deny egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: apps
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

This policy isolates **egress** of `apps` Pods. A very common side effect is that **DNS queries are also disallowed**, causing apps to report “could not resolve host” even though CoreDNS is healthy.

Note that **even the same namespace** is not automatically exempted. When relying on a default-deny model, you must open required flows: application, DNS, monitoring, health checks, connections to dependencies, and infrastructure-specific traffic paths.

### 5.4. `policyTypes` and directional isolation

By default, when no NetworkPolicy selects a Pod in a specific direction, that Pod is generally **not isolated by NetworkPolicy** in that direction. A Pod is ingress-isolated when at least one policy selects it with `Ingress` in `policyTypes`; similarly for egress.

| Configuration | Selected Pod's Ingress | Selected Pod's Egress |
| --- | --- | --- |
| No policy selects Pod | Not isolated by NetworkPolicy by default | Not isolated by NetworkPolicy by default |
| Only `policyTypes: [Ingress]` | Per ingress allow rules | Not isolated by this policy |
| Only `policyTypes: [Egress]` | Not isolated by this policy | Per egress allow rules |
| `policyTypes: [Ingress, Egress]` | Per ingress allow rules | Per egress allow rules |

If `policyTypes` is omitted, the API has defaulting rules based on the ingress/egress fields; to avoid misinterpretation in lessons and production, **explicitly declare** the directions you intend to control.

## 6. Ingress and egress: both ends of a connection must allow

From source Pod `frontend` connecting to target Pod `inventory`:

```mermaid
flowchart LR
    subgraph ClientNS["Namespace: frontend"]
      F["Pod frontend
      role=frontend"]
      E["Egress NetworkPolicy
      applies to F"]
    end
    subgraph ServerNS["Namespace: apps"]
      I["Ingress NetworkPolicy
      applies to API"]
      P["Pod inventory
      app=inventory"]
    end
    F -->|"new TCP connection"| E
    E -->|"Destination and port allowed?"| I
    I -->|"Source and port allowed?"| P
```

If **both ends are isolated by NetworkPolicy in their respective directions**, a new connection is established only when:

- An egress policy selects the source Pod and **allows** traffic to the target Pod/port;
- An ingress policy selects the target Pod and **allows** traffic from the source Pod/port.

If one end is non-isolated in its direction, it needs no separate allow rule for that direction. Return packets of an allowed connection are typically handled by the implementation's **stateful/connection tracking** mechanism; you do not need reverse rules for each response packet. However, NAT/conntrack details and special protocols should be checked against the real CNI.

### 6.1. Corresponding egress AND example

The following example sits in namespace `frontend` and selects only Pods with `role: frontend`. It allows TCP/8080 egress to `app=inventory` Pods **belonging to namespaces with `segment=services`**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-inventory
  namespace: frontend
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: services
          podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
```

**Here the top-level `podSelector` selects the source Pod `frontend`**, while `egress.to[].podSelector` selects **the target Pod `inventory`**. Both `namespaceSelector` and `podSelector` inside `to[0]` are AND just like in ingress.

This is **only a policy-reading example**, not applied in the lab below. When egress isolation is enabled on `frontend`, this policy **does not yet allow DNS** or other services the app needs. If the client calls `inventory` via DNS, you must also allow traffic to the cluster's resolver per real policy.

### 6.2. DNS must be treated as a separate egress flow

For egress default-deny, a DNS rule usually needs to cover both **UDP/53 and TCP/53**, since many resolvers can use TCP for certain queries or fallback. Conceptual pattern:

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
```

**Do not copy this snippet into a real cluster without verifying.** The `k8s-app: kube-dns` label and DNS Pod location may differ; some clusters use NodeLocal DNSCache or another resolver, and enforcement on Service VIP/NAT paths depends on the CNI. Check the **DNS nameserver in the client's `/etc/resolv.conf`**, Pod/Namespace labels of the DNS implementation, and recommended network policies of your platform.

An egress rule allowing only the inventory Pod while forgetting DNS can create a situation where **calling the Pod IP directly succeeds yet calling the Service by name fails to resolve**. These are two separate issues: one is connection permission, the other is address discovery.

### 6.3. NetworkPolicy does not natively understand Service names

Standard Kubernetes NetworkPolicy relies on Pod/namespace selectors or `ipBlock`/CIDRs, along with L4 ports and protocols. It **has no standard fields** like `toService: catalog` or `toFQDN: api.example.com`, and no HTTP path/Host/JWT policies.

When a client calls a Service ClusterIP, traffic is eventually directed to a backend Pod IP. Where policy is applied relative to DNAT/SNAT can vary by plugin and packet path; do not assume an `ipBlock` containing a ClusterIP will allow the right Service across every CNI. For **internal Pods**, using appropriate namespace/pod selector combinations is usually clearer and more durable than locking to Pod IPs or Service CIDRs.

## 7. Safe selector design: RBAC, namespace labels, and NetworkPolicy limits

### 7.1. Namespace labels are a security decision

When using:

```yaml
namespaceSelector:
  matchLabels:
    training.example.com/segment: approved
```

anyone permitted to add `training.example.com/segment=approved` to a Namespace can put Pods inside it **into the allowed scope**, even if they previously had no API access.

Therefore:

- RBAC/admission must restrict **who can modify Namespace labels** used in security rules.
- In multi-tenant environments, do not let each team self-assign an “approved” label without verification.
- Use governed label keys with owners and grant/revoke workflows, rather than arbitrary labels.
- When reviewing a policy, check **which Namespace objects currently carry matching labels**, not just static YAML.

Modern Kubernetes usually attaches `kubernetes.io/metadata.name` to Namespaces, though usage still depends on version and governance policy. Name-based labels help reference exact namespaces, while grouping labels fit when multiple namespaces share a trust zone.

### 7.2. Distinguishing Pod labels from permission to run Pods

Anyone permitted to create/edit Pod templates in an approved namespace can add `role: frontend` so new Pods match the policy. Therefore, **labels are not cryptographic identities**; if policies rely on labels, you must govern permissions to create/edit workloads, namespace membership, and admission.

NetworkPolicy is useful for narrowing network paths, yet applications still need **TLS/mTLS, authentication, and authorization** for sensitive data. Do not treat a Pod carrying `role=frontend` as authenticated like a trusted client.

### 7.3. `ipBlock` is for CIDRs, not a replacement for selectors

A peer can use `ipBlock` to specify an IP range:

```yaml
from:
  - ipBlock:
      cidr: 192.0.2.0/24
      except:
        - 192.0.2.128/25
```

`192.0.2.0/24` belongs to an illustrative documentation range, not for deployment. `ipBlock` is useful for out-of-cluster ranges with predictable scopes, whereas changing Pod IPs and multiple NAT paths make CIDR-based policies hard to manage for Pod–Pod communication. **You cannot combine `ipBlock` with `podSelector`/`namespaceSelector` inside the same NetworkPolicyPeer**; they are mutually exclusive peer forms per the API.

### 7.4. Flows standard NetworkPolicy does not guarantee blocking

Do not treat NetworkPolicy as a complete node firewall:

- **Pods using `hostNetwork`:** how NetworkPolicy applies to host-networked Pods depends on the CNI; some implementations treat their traffic differently from regular Pods.
- **Pod ↔ node traffic and host paths:** there are exceptions/limits per the NetworkPolicy model and CNI. Do not use NetworkPolicy as the sole layer locking down communication with kubelet/host.
- **Loopback traffic within the same Pod:** containers share the Pod network namespace, while NetworkPolicy usually controls flows crossing Pod boundaries; do not use NetworkPolicy to fully isolate two containers in the same Pod.
- **Layer 7 and identity:** HTTP paths, headers, JWTs, users, and certificate identities are not standard NetworkPolicy conditions.
- **CNI without enforcement:** the API server still saves NetworkPolicy even when the plugin does not enforce, making “policy exists” a false security signal.

Technologies like CiliumNetworkPolicy, Calico GlobalNetworkPolicy, or service mesh policies may add non-standard features, **but those are separate APIs and semantics**, not to be inferred from `networking.k8s.io/v1`.

## 8. Lab: creating four source Pods to distinguish AND and OR

### 8.1. Goals, conditions, and safety

The lab uses a **`kind`/minikube cluster or an isolated test cluster with a CNI that enforces Kubernetes NetworkPolicy**. Not every default `kind`/minikube configuration supports NetworkPolicy enforcement. **Check the plugin or confirm with an administrator first**; if the plugin does not enforce, resources will still be created, but allow/deny results will not be reliable.

We create **three namespaces**:

| Namespace | Namespace Label | Role |
| --- | --- | --- |
| `np-apps-lab` | `training.example.com/segment=services` | Holds the target API Pod and one same-namespace frontend Pod |
| `np-clients-lab` | `training.example.com/segment=approved` | Holds an approved frontend and a non-frontend worker |
| `np-outsiders-lab` | `training.example.com/segment=outsider` | Holds a frontend in an unapproved zone |

Diagram:

```mermaid
flowchart LR
    subgraph Approved["np-clients-lab — segment=approved"]
      AF["frontend-approved
      role=frontend"]
      AW["worker-approved
      role=worker"]
    end
    subgraph Outsiders["np-outsiders-lab — segment=outsider"]
      OF["frontend-outsider
      role=frontend"]
    end
    subgraph Apps["np-apps-lab — segment=services"]
      LF["frontend-local
      role=frontend"]
      API["api
      app=api, TCP/8080"]
    end
    AF --> API
    AW --> API
    OF --> API
    LF --> API
```

**Test objectives:**

1. Before applying policies, all four clients **can** call the backend on a lab cluster without another default-deny.
2. With the AND policy, **only** `frontend-approved` can call the API.
3. When updating **that same policy** to OR, `worker-approved` and `frontend-local` are also allowed; `frontend-outsider` remains blocked.
4. After deleting the lab policy, the system returns to having no ingress isolation created by this policy.

The lab **creates no real Secrets, uses no `hostNetwork`/`hostPath`/`privileged`, and alters no routes/iptables/CNI on nodes**. Create, patch, and delete commands run only inside the lab namespaces you own. HTTP data is a dummy string with no side effects.

### 8.2. Verifying context, namespaces, and CNI

Replace `LAB_CONTEXT` with your actual context after checking the list:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace np-apps-lab
kubectl --context LAB_CONTEXT get namespace np-clients-lab
kubectl --context LAB_CONTEXT get namespace np-outsiders-lab
```

`NotFound` is normal if the namespaces have not been created yet. If a name is already in use, **do not overwrite/delete it**: pick another set of names and replace them consistently in manifests, policies, and URLs. If the cluster has admission automatically installing NetworkPolicies in new namespaces, inspect the baseline and existing policies before interpreting results.

**A NetworkPolicy-enforcing CNI is required.** `kubectl api-resources` listing `networkpolicies` only proves the API exists, **not that the plugin enforces it**. You can check lab docs/config provided by the administrator and compare pre/post-policy states with traffic tests in the next steps, but do not change the CNI on a shared cluster.

### 8.3. Backend API and four client Pods manifest

Save the content below as `np-selectors-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: np-apps-lab
  labels:
    training.example.com/segment: services
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: np-clients-lab
  labels:
    training.example.com/segment: approved
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: np-outsiders-lab
  labels:
    training.example.com/segment: outsider
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-page
  namespace: np-apps-lab
data:
  index.html: |
    network-policy-demo-ok
---
apiVersion: v1
kind: Pod
metadata:
  name: api
  namespace: np-apps-lab
  labels:
    app: api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["exec httpd -f -p 0.0.0.0:8080 -h /site"]
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: page
          mountPath: /site
          readOnly: true
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 3
        timeoutSeconds: 2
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
    - name: page
      configMap:
        name: api-page
---
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: np-apps-lab
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend-approved
  namespace: np-clients-lab
  labels:
    role: frontend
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
---
apiVersion: v1
kind: Pod
metadata:
  name: worker-approved
  namespace: np-clients-lab
  labels:
    role: worker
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
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend-outsider
  namespace: np-outsiders-lab
  labels:
    role: frontend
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
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend-local
  namespace: np-apps-lab
  labels:
    role: frontend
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

- Pod `api` is the **protected target**, labeled `app=api` and listening on `0.0.0.0:8080`; Service `api` also uses port 8080 to avoid port confusion while learning selector logic.
- ConfigMap holds only a static test page `network-policy-demo-ok`, with no credentials.
- Client Pods open no listeners and mount no ServiceAccount token, only sending HTTP GETs to the Service.
- Each client has a distinct namespace/Pod label combination to distinguish **AND vs. OR**.
- Namespaces enforce `restricted` Pod Security; containers run non-root, without `privileged`/`hostNetwork`/`hostPath`, and with small requests/limits. This is a lab config, not representative of production sizing.

### 8.4. Start up and verify the policy-free baseline

```bash
kubectl --context LAB_CONTEXT apply -f np-selectors-lab.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  wait --for=condition=Ready pod/api --timeout=120s
kubectl --context LAB_CONTEXT -n np-apps-lab \
  wait --for=condition=Ready pod/frontend-local --timeout=120s
kubectl --context LAB_CONTEXT -n np-clients-lab \
  wait --for=condition=Ready pod/frontend-approved --timeout=120s
kubectl --context LAB_CONTEXT -n np-clients-lab \
  wait --for=condition=Ready pod/worker-approved --timeout=120s
kubectl --context LAB_CONTEXT -n np-outsiders-lab \
  wait --for=condition=Ready pod/frontend-outsider --timeout=120s

kubectl --context LAB_CONTEXT -n np-apps-lab get pods,services -o wide
kubectl --context LAB_CONTEXT -n np-apps-lab get endpointslices \
  -l kubernetes.io/service-name=api
kubectl --context LAB_CONTEXT -n np-apps-lab get networkpolicies
```

Before adding NetworkPolicies, test from **all four sources**. The URL includes the namespace so it does not depend on the client's namespace:

```bash
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/

kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/worker-approved -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/

kubectl --context LAB_CONTEXT -n np-outsiders-lab \
  exec pod/frontend-outsider -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/

kubectl --context LAB_CONTEXT -n np-apps-lab \
  exec pod/frontend-local -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/
```

In newly created namespaces with no policies and normal cluster networking, **all four commands should return `network-policy-demo-ok`**. If the baseline fails, **stop**: check Service/EndpointSlice, DNS, admission-created NetworkPolicies, CNI, Pod readiness, and namespaces. Do not continue creating policies and then infer causes from a broken baseline.

### 8.5. Phase A — apply the AND policy

Save as `np-policy-and.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-selected-clients
  namespace: np-apps-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Both selectors sit **inside one `from[0]` element**. Apply and inspect:

```bash
kubectl --context LAB_CONTEXT apply -f np-policy-and.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  get networkpolicy api-from-selected-clients -o yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  describe networkpolicy api-from-selected-clients
```

Wait for the CNI/dataplane to converge, then **re-run the four `wget` commands from step 8.4**. Expected:

| Source client | Namespace | Pod label | Allowed by AND? |
| --- | --- | --- | --- |
| `frontend-approved` | `segment=approved` | `role=frontend` | **Yes** |
| `worker-approved` | `segment=approved` | `role=worker` | **No** |
| `frontend-outsider` | `segment=outsider` | `role=frontend` | **No** |
| `frontend-local` | `segment=services` | `role=frontend` | **No** |

Commands testing **blocked** Pods are expected to return non-zero/time out; that is the **correct result** of the test. Because standard NetworkPolicy does not require a proxy to return HTTP 403, you will normally see a timeout or network error, **not a JSON “Forbidden.”** If results do not match immediately, wait briefly, try a new connection, and inspect policies/labels; do not rely on a TCP connection established before the policy changed.

### 8.6. Phase B — change **the same policy** to OR

Save as `np-policy-or.yaml` with **the exact same `metadata.name` and `metadata.namespace`** to update the existing policy, **without creating a second policy**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-selected-clients
  namespace: np-apps-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Both selectors are now **two elements `from[0]` and `from[1]`**, so this is **OR**:

```bash
kubectl --context LAB_CONTEXT apply -f np-policy-or.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  get networkpolicy api-from-selected-clients -o yaml
```

Wait for the policy to be applied by the dataplane, then re-run **the exact same four `wget` commands**:

| Source client | Reason under OR | Expected |
| --- | --- | --- |
| `frontend-approved` | Approved namespace satisfies branch 1; branch 2 doesn't matter | **Allowed** |
| `worker-approved` | Approved namespace satisfies branch 1 despite `role=worker` | **Allowed** |
| `frontend-outsider` | Namespace not approved; standalone `podSelector` in branch 2 only checks `np-apps-lab` | **Blocked** |
| `frontend-local` | Same namespace as policy (`np-apps-lab`) and `role=frontend`, so satisfies branch 2 | **Allowed** |

**Comparing Phase A vs. B:** changing the position of just **one `-` dash** granted API access to **two additional sources**. That is why you must review YAML structure and test **disallowed** sources, rather than only confirming that valid sources still connect.

### 8.7. Extending reasoning without creating more policies

If Phase B replaced `from` with only:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        training.example.com/segment: approved
```

then **all Pods from the approved namespace** would be allowed, while `frontend-local` would no longer be allowed solely for its frontend label.

If using:

```yaml
from:
  - namespaceSelector: {}
    podSelector:
      matchLabels:
        role: frontend
```

then **`frontend-approved`, `frontend-outsider`, and `frontend-local`** would be allowed, while `worker-approved` would not. This is AND between **all namespaces** and **`role=frontend`**.

If using only:

```yaml
from:
  - podSelector:
      matchLabels:
        role: frontend
```

then **only `frontend-local`** would be allowed among the four clients, because a standalone peer `podSelector` is scoped to namespace `np-apps-lab`.

You do not have to apply these variants. Build the truth table yourself first, and if you want to test them in the lab, **update the same single policy**, avoiding keeping multiple policies selecting `api` since they additively combine and spoil the control comparison.

### 8.8. Restoring narrow permissions and cleanup

If not cleaning up immediately, return to the verified AND policy:

```bash
kubectl --context LAB_CONTEXT apply -f np-policy-and.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  get networkpolicy api-from-selected-clients -o yaml
```

To return to **a state with no lab-created policies**, delete only that policy:

```bash
kubectl --context LAB_CONTEXT -n np-apps-lab \
  delete networkpolicy api-from-selected-clients
kubectl --context LAB_CONTEXT -n np-apps-lab get networkpolicies
```

After deletion, clients can call the API again **if no other policy is isolating the Pod**, depending on lab cluster settings. Remember NetworkPolicy is enforced asynchronously, so wait for convergence and test new connections if re-checking the baseline.

Delete all three namespaces only when **all three were created by you separately and contain no resources belonging to others**:

```bash
kubectl --context LAB_CONTEXT get namespace np-apps-lab
kubectl --context LAB_CONTEXT get namespace np-clients-lab
kubectl --context LAB_CONTEXT get namespace np-outsiders-lab
kubectl --context LAB_CONTEXT delete namespaces \
  np-apps-lab np-clients-lab np-outsiders-lab --wait=false
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/np-apps-lab --timeout=120s
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/np-clients-lab --timeout=120s
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/np-outsiders-lab --timeout=120s
```

If namespaces are shared, **do not delete the Namespaces**; delete only the exact Pods `api`, `frontend-local`, ConfigMap/Service `api-page`/`api`, the two Pods in `np-clients-lab`, Pod `frontend-outsider`, and the lab-created policy after verifying owners. Do not remove other teams' namespace labels/NetworkPolicies. The lab does not alter Nodes, CNIs, firewalls, or cluster-wide Services.

## 9. Diagnosing when NetworkPolicy produces unexpected results

### 9.1. Connections blocked despite writing an allow rule

| Symptom | Hypothesis to check | Evidence/action |
| --- | --- | --- |
| Namespace thought to be approved is blocked | Namespace label has wrong key/value or was changed | `get namespaces --show-labels`; compare with `namespaceSelector` |
| Pod labeled `frontend` is blocked | Pod is in a different namespace from policy, peer only has `podSelector` | Check whether `namespaceSelector` is in the same peer |
| Client allowed on ingress still times out | Source is **egress-isolated**, DNS blocked, or Service broken | Read policies in source namespace, test DNS and Pod IP |
| HTTP via DNS fails, Pod IP works | DNS egress/search domain/resolver | `resolv.conf`, `nslookup`, and DNS policies |
| Target Pod NotReady | Service/EndpointSlice has no serving backend | `get endpointslices`, readiness, and backend logs |
| Rule allows TCP/8080 yet server listens on 9090 | Wrong port or bind address | Pod listener, `Service.port/targetPort` |
| `get` shows NetworkPolicy yet all clients enter | CNI does not enforce or policy misses target Pod/direction | Verify CNI enforcement, `spec.podSelector`/`policyTypes` |
| AND rule seems to allow too much | **Another policy** selects Pod and allows traffic; or indentation became OR | List all NetworkPolicies selecting Pod |
| Only one node/Pod group differs | CNI rollout/dataplane, `hostNetwork`, node networking | Check node placement and implementation logs per permissions |
| After changing policy, old connections stay alive | Conntrack/connection reuse or dataplane hasn't converged | Open new TCP connection and wait for sync |

### 9.2. First read-only commands to run

Substitute `LAB_CONTEXT`, namespaces, and Pod names for an authorized environment:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespaces --show-labels
kubectl --context LAB_CONTEXT -n np-apps-lab get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n np-clients-lab get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n np-outsiders-lab get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n np-apps-lab get networkpolicies -o yaml
kubectl --context LAB_CONTEXT -n np-clients-lab get networkpolicies -o yaml
kubectl --context LAB_CONTEXT -n np-apps-lab describe pod api
kubectl --context LAB_CONTEXT -n np-apps-lab get service api -o yaml
kubectl --context LAB_CONTEXT -n np-apps-lab get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
```

Do not treat `kubectl describe networkpolicy` as a complete firewall traffic trace: the Kubernetes API shows **declared** policy, while actual traffic enforcement must be verified via the CNI/dataplane and real tests.

### 9.3. Distinguishing NetworkPolicy from DNS or Service failures

From a source Pod in the lab:

```bash
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- cat /etc/resolv.conf
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- nslookup api.np-apps-lab.svc
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- \
  wget -T 3 -O - http://api.np-apps-lab.svc:8080/
```

If DNS resolves yet HTTP times out, check ingress/egress allows, Service backend, and Pod listener. If DNS times out before HTTP even starts, investigate resolver/DNS egress/NetworkPolicies in the client namespace. If HTTP returns `404`, an HTTP server replied; that is usually an application/path issue, **not proof NetworkPolicy is blocking**.

### 9.4. Checking permissions without escalating them

```bash
kubectl --context LAB_CONTEXT auth can-i get networkpolicies -n np-apps-lab
kubectl --context LAB_CONTEXT auth can-i create networkpolicies -n np-apps-lab
kubectl --context LAB_CONTEXT auth can-i update namespaces
kubectl --context LAB_CONTEXT auth can-i create pods -n np-clients-lab
```

NetworkPolicy uses Namespace and Pod labels, so anyone permitted to **label Namespaces or create Pods with trusted labels** can influence match scope. `auth can-i` commands only check permissions of the current identity; they grant no new permissions. Do not grant `cluster-admin`, open `namespaceSelector: {}`, or delete default-deny to bypass missing debug permissions.

## 10. Policy review and change control in production

### 10.1. Logic checklist before merging

| Question | What to verify |
| --- | --- |
| Which namespace is the policy in? | Right `metadata.namespace`, not mixing up client vs. server namespaces |
| Who does `spec.podSelector` protect? | Target Pods have right labels and actually live in that namespace |
| Which Namespaces does `namespaceSelector` select? | Actual metadata labels and who can edit them |
| Which Pods does peer `podSelector` select? | Actual Pod labels, default same namespace vs. paired `namespaceSelector` |
| Is a single peer using AND or multiple peers using OR? | Each `-` in `from[]`/`to[]` and YAML indentation |
| Do rules open additional OR paths? | List **all** `ingress[]`/`egress[]` and other NetworkPolicies |
| Does `policyTypes` match the right directions? | Ingress, Egress, or both |
| Are ports/protocols accurate? | TCP/UDP/SCTP, real listener port, and Service `targetPort` |
| Is DNS allowed when isolating egress? | Resolver from `resolv.conf`, NodeLocal DNSCache/CNI, TCP and UDP 53 |
| Is a policy controller/CNI enforcing? | Verified NetworkPolicy enforcement capability |
| Are there `hostNetwork` or node-specific risks? | Do not rely solely on NetworkPolicy for host/localhost |
| Are disallowed sources tested? | At least one positive and multiple negative tests |
| Are rollback and monitoring ready? | Source manifest/Helm/GitOps, error/latency/connection counts, and owner |

### 10.2. Recommended workflow

1. **Identify assets:** which backends need protection, which ports, and which clients have valid business reasons.
2. **Model source/destination sets:** build a table of namespace labels + Pod labels; do not start writing YAML before knowing the allow matrix.
3. **Choose narrow selectors:** prefer a single AND peer when the requirement is “Pods with role X belonging to team Y namespaces.”
4. **Explicitly declare `policyTypes` and ports/protocols:** avoid implicit defaults; watch out for DNS egress and infrastructure traffic.
5. **Audit all NetworkPolicies selecting the same Pod:** because allow rules are additive, an older policy could widen scope.
6. **Verify in a lab/staging environment with a matching CNI:** test valid sources, wrong-label sources, wrong-namespace sources, and connections through Services.
7. **Review label permissions:** who can alter Namespace labels/Pod templates, admission policies, and related RBAC permissions.
8. **Deploy from desired-state source:** reviewed GitOps/Helm/manifests, not just patching the live cluster.
9. **Monitor post-apply:** connection errors, DNS failures, Pod readiness, CNI metrics if available, and change history.
10. **Controlled rollback:** restore a verified version; do not delete all default-denies or widen selectors to `{}` as a “temporary fix” in production.

### 10.3. Anti-patterns to avoid

- Putting `namespaceSelector` and `podSelector` under **two `-` dashes** and thinking it is AND.
- Using a standalone `podSelector` to select sources in a different namespace from the NetworkPolicy.
- Using `namespaceSelector: {}` to “fix an error” and accidentally allowing all namespaces.
- Treating Namespace labels as verified if tenants can edit them themselves.
- Using `ipBlock` with dynamic Pod IP ranges or Service IPs and assuming NAT behavior is identical across all CNIs.
- Adding default-deny Egress while forgetting DNS, time sync, telemetry, and required dependencies.
- Concluding NetworkPolicy is secure just because the API server accepted the manifest, without verifying CNI enforcement.
- Creating a new default-deny thinking it will override old allow rules.
- Using NetworkPolicy to replace application-layer authorization/TLS.
- Expanding access by modifying Pod/Namespace labels and CNI/Nodes in production just to run a lab exercise.

## 11. Advanced scenarios for independent reasoning

### A. API needs to accept two separate source groups

API `payments` allows (1) frontend Pods in namespace `approved` and (2) monitoring Pods in namespace `observability`. This is **OR between two groups**, yet each group requires **AND between Namespace and Pod labels**:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: approved
        podSelector:
          matchLabels:
            role: frontend
      - namespaceSelector:
          matchLabels:
            access-group: observability
        podSelector:
          matchLabels:
            role: metrics-scraper
    ports:
      - protocol: TCP
        port: 8080
```

Read as:

\[
(\text{approved namespace}\land\text{frontend Pod})
\lor
(\text{observability namespace}\land\text{metrics-scraper Pod}).
\]

If metrics uses port `9090` and frontend uses `8080`, split into **two ingress rules**, each pairing the exact source and port. Putting both ports in one rule would allow **both source groups** on both ports, wider than needed.

### B. Allowing all Pods from namespaces in the same environment

Using only `namespaceSelector` makes sense **if the policy truly intends to trust every Pod in the selected namespaces**:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        environment: staging
```

This does not mean frontend-only. When the staging namespace contains batch jobs, cron jobs, and debug Pods, they can connect to the backend too. Add `podSelector` to **the same peer** if you need to restrict workload types.

### C. Allowing only Pods in the same namespace

```yaml
from:
  - podSelector: {}
```

This rule allows Pods **in the NetworkPolicy's namespace**, not every Pod cluster-wide. It can be useful for an intra-namespace application, though it does not replace policies limiting who can deploy Pods into that namespace.

### D. Allowing a single exact port with namespaceSelector and podSelector

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: approved
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8443
```

Port `8443` in the rule is the **destination port for ingress traffic**. If the Service front port is `443` while the backend listens on `8443`, verify the Service/NetworkPolicy path per implementation; do not infer from the client-facing port that the target NetworkPolicy must also use 443.

### E. Why can't you create a “deny outsider namespace only” via a new policy?

Standard Kubernetes NetworkPolicy **only has allows**, and isolation is triggered when a policy selects Pods in a direction. To block outsiders, you must ensure **no allow rule exists** for outsiders across **all** policies selecting the target Pod. Adding a NetworkPolicy with `ingress: []` will not override a broad `namespaceSelector: {}` rule in another policy.

### F. Policies are only accurate when labels are trustworthy

If production namespaces use `access-group=approved` managed by a controller, selectors can stay reliable. If every team can edit Namespace labels freely, someone without NetworkPolicy edit permissions could change a label to enter the allowed set. Protecting label permissions is part of the **administrative security boundary**, not a decorative detail.

## 12. Self-check questions and summary

1. **Where does a NetworkPolicy's `spec.podSelector` select Pods?** Only Pods belonging to the NetworkPolicy's namespace, by label selector.
2. **Where does `ingress.from[].podSelector` without `namespaceSelector` select source Pods?** Within the NetworkPolicy's namespace.
3. **Which labels does `namespaceSelector` match?** Namespace `metadata.labels`, not Pod labels.
4. **What do two selectors placed in the same peer mean?** AND: the namespace must match and the Pod inside that namespace must also match.
5. **What do two `from` elements—one with only `namespaceSelector` and one with only `podSelector`—mean?** OR between all Pods of the selected namespaces and Pods matching the label in the policy's namespace.
6. **How do you allow `frontend` in any namespace?** A single peer with `namespaceSelector: {}` and `podSelector.matchLabels.role: frontend`.
7. **Does `podSelector: {}` at the `spec` level allow traffic?** It does not allow traffic on its own; it only selects **all Pods in the namespace** for the policy to govern. Ingress/egress rules determine the allow set.
8. **How do `ingress: []` and `ingress: - {}` differ?** An empty list provides no allow rules; an empty rule allows unrestricted ingress from/ports within rule scope.
9. **Two NetworkPolicies select the same Pod, one allowing source A and one allowing source B: is source B blocked by policy A?** No. Allow rules are additive.
10. **Does an ingress policy allowing only TCP/8080 automatically block egress?** No, if it only has `policyTypes: [Ingress]` and no other egress policy isolates the Pod.
11. **Source is egress-isolated, destination allows ingress: is the connection guaranteed to succeed?** Not yet. Source egress must also allow it; DNS, routing, Services, and listeners can still fail.
12. **Why does default-deny Egress often cause apps to report “DNS could not resolve”?** Because traffic to the resolver is disallowed unless a DNS egress rule exists.
13. **Can another namespace label itself `approved` to bypass a selector policy?** It can enter the allowed set; RBAC/admission label governance is required.
14. **Does standard NetworkPolicy inspect HTTP paths/Host or JWTs?** No. Those are L3/L4 conditions; use app-layer policies/authorization or appropriate systems.
15. **Should `ipBlock` replace Pod selectors for internal Pods whose IPs constantly change?** Not by default; Pod/Namespace selectors are generally more durable and avoid dynamic IP/NAT dependencies.
16. **Why is testing only valid sources insufficient?** A miswritten OR rule still allows valid sources while simultaneously opening invalid sources; negative tests are needed.
17. **All clients still connect despite a NetworkPolicy: what should you check?** CNI enforcement, `policyTypes`/`spec.podSelector`, source/target labels, and other allow policies.
18. **Does adding default-deny ingress remove permissions from an older allow policy?** No. To narrow access, edit all permissive rules selecting the Pod.
19. **In the lab, why was `frontend-local` blocked under AND yet allowed under OR?** Under AND the local namespace lacks `segment=approved`; under OR the standalone `podSelector` branch selects `frontend` in the policy's namespace.
20. **Does a NetworkPolicy resource guarantee the cluster blocks packets?** No. You need an enforcing CNI and verification with real connections.

### Key takeaways

- **`spec.podSelector` selects protected Pods in the policy's namespace**; `podSelector` in `from`/`to` describes source/destination peers.
- **`namespaceSelector` selects Namespaces by label**; `podSelector` selects Pods by label. Both selectors in **the same peer** form **AND**.
- **Two different peers form OR**. A single YAML dash can turn “frontend in approved namespaces” into “all Pods in approved or frontend in the current namespace.”
- **`namespaceSelector: {}` means all namespaces; `podSelector: {}` means all Pods in the corresponding scope**, not default deny.
- **Standard NetworkPolicy only declares allows and policies are additive**; inspect all policies selecting a Pod for Ingress/Egress.
- **Egress default deny can block DNS**, while Service/EndpointSlice/Pod readiness and the CNI dataplane remain separate layers to diagnose.
- **Labels are not self-authenticating security identities**; RBAC/admission and Namespace/Pod label governance are required.
- **Do not modify the CNI or loosen `namespaceSelector: {}` in production to fix errors**. Model the Pod set, test both allowed and disallowed sources, and deploy from desired state.

When writing NetworkPolicy, the most important question is not “are `podSelector` and `namespaceSelector` present?”, but **“are the two selectors inside the same peer or in two separate peers, and which namespace's Pods does each peer evaluate?”** Answering this accurately helps design network policies that are readable, verifiable, and prevent accidentally exposing protected workloads.
