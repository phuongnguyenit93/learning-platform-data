# Lab: Adding Network Policy for Containers or Kubernetes

## 1. Security Problem: Containers Running Does Not Mean the Network Is Segmented

When deploying containerized applications, many teams focus on Pods running smoothly, Services resolving DNS, and traffic flowing between components. However, without restricting **east–west** connections between workloads, a compromised container can probe internal services unrelated to business needs. Perimeter VPC segmentation or external firewalls alone may be insufficient to stop this.

**Kubernetes NetworkPolicy** is an API resource describing **permitted** policies for incoming (*ingress*) and outgoing (*egress*) traffic of a group of Pods. Actual enforcement depends on the **CNI/network policy engine** installed on the cluster. This brings **least privilege**, **default deny**, and **microsegmentation** into container environments, reinforcing defense layers alongside firewalls, VPNs, IDS/IPS, DNS security, and traffic monitoring.

This exercise belongs to the **Network Security Lab Project** chapter of the **SECURITY_NETWORK_SECURITY** module. We will create a safe lab environment simulating **frontend → api** plus an unauthorized client, then sequentially implement:

1. Measure traffic **before** applying policies.
2. Set **default deny ingress** for the test namespace.
3. Permit only Pods labeled `app=frontend` to connect to `api` on TCP/80.
4. Restrict **frontend egress** to reach only the API and approved DNS service.
5. Verify permitted/blocked flows, analyze DNS/CNI failures, and inspect policies.
6. Test an additional cross-namespace policy, then revoke it to demonstrate the **additive** nature of NetworkPolicy.
7. Clean up all lab resources and compare the model with Docker Compose.

**Lab deliverables:** sample manifests, before/after connectivity matrix, verification results, explanation of policy semantics, production rollout checklist, and rollback plan.

> **Scope limit:** execute on an **authorized lab cluster or namespace**, never applying default-deny to production/shared-service namespaces without surveying dependencies and having a recovery plan. Commands here can sever connectivity to selected Pods if applied to the wrong scope.

## 2. Learning Objectives and Completion Criteria

After this lab, learners can:

- Explain the difference between **Kubernetes Services**, external cluster firewalls, CNIs, and NetworkPolicies.
- Understand when a Pod is considered **isolated** in ingress or egress directions.
- Write `podSelector`, `namespaceSelector`, `policyTypes`, `ingress`, `egress`, and `ports` accurately per intent.
- Build an allowlist based on **workload labels** rather than ephemeral Pod IPs.
- Understand how NetworkPolicy evaluates as the **union of allow rules**, with no “first match wins” ordering and no higher-priority `deny` rules.
- Verify DNS, TCP/80, blocked traffic, and distinguish **policy deny** from application/DNS/routing failures.
- Spot tricky edge cases: CNIs lacking enforcement, NodeLocal DNSCache, Service NAT, hostNetwork, IPv6, existing established sessions, and policy drift.
- Describe the roles of GitOps, RBAC, admission guardrails, and flow observability in container network security.

**Success criteria:** `frontend` reaches `api`; `intruder` cannot reach `api`; after restricting egress, `frontend` still resolves names and reaches `api`, yet cannot reach a test service **outside the allowlist**. When conditional policy is removed, behavior returns to baseline. Results must be proven experimentally, not just via `kubectl apply` succeeding.

## 3. Prerequisites and Lab Safety

### 3.1. Technical Requirements

| Component | Requirement |
|---|---|
| Kubernetes | Lab cluster with `networking.k8s.io/v1` API and a dedicated authorized namespace |
| CNI/policy engine | **Must genuinely support and enable Kubernetes NetworkPolicy enforcement**; e.g., configured Calico, Cilium, or an equivalent enforcing plugin |
| Permissions | Ability to create namespaces, Deployments, Pods, Services, and NetworkPolicies within lab scope |
| Tools | `kubectl`, connected to the exact lab context, shell for saving manifests |
| Lab workloads | Nginx and BusyBox images from an approved registry, matching cluster CPU architecture |
| DNS | CoreDNS or equivalent DNS service; know the actual DNS namespace and Pod labels |
| Observability | Permission to read Pods/Services/Policies, events, logs, and relevant policy engine telemetry |

**Important note:** Kubernetes accepts `NetworkPolicy` objects via the API even when the network plugin does not enforce them. Thus, `kubectl apply` succeeding **does not prove** traffic is blocked. A cluster using a basic non-enforcing network plugin (such as many default kindnet setups) will not yield valid results for this lab. Verify the CNI and choose an enforcing cluster first.

In practice, `kubectl get pods -n kube-system` shows network components, yet Pod names **do not by themselves prove** enforcement. Rely on platform owner documentation, a controlled allow/deny test in a test namespace, and CNI telemetry.

### 3.2. Operational Boundaries

- `netpol-lab` and `netpol-external` below are strictly lab namespace names. Never delete or use them if they belong to another application.
- Never apply `podSelector: {}` to a production namespace without impact assessment; that selector matches **every Pod in the namespace**.
- Do not scan IP ranges or probe data/workloads outside authorized scope. Test only endpoints created inside the lab.
- Before starting, verify `kubectl config current-context` and `kubectl cluster-info` to confirm the exact cluster.
- If networking is broken, **stop and ask the owner**; never add broad any-any policies as a quick workaround.
- In organizations, manifests should pin images by reviewed digests under controlled change processes. Tags in these examples illustrate basic execution.

## 4. Topology and Desired Flows

We use two namespaces:

- `netpol-lab`: Pod `frontend` (authorized client), Pod `intruder` (unauthorized client), Deployment/Service `api`.
- `netpol-external`: Deployment/Service `public-echo` to test **unauthorized egress** after applying policy. The name “public” is purely for distinction and **is not exposed to the Internet**.
- `kube-system`: cluster DNS (if using CoreDNS with matching labels). DNS implementation varies across clusters and must be verified.

~~~mermaid
flowchart TD
  subgraph LAB["Namespace netpol-lab"]
    FE["frontend | app=frontend"]
    IN["intruder | app=intruder"]
    API["api Pod | app=api | TCP 80"]
    SVC["Service api | ClusterIP"]
    FE -->|"Allowed: TCP 80"| SVC
    IN -.->|"Denied ingress"| SVC
    SVC --> API
  end
  subgraph EXT["Namespace netpol-external"]
    PE["Service/Pod public-echo | TCP 80"]
  end
  subgraph SYS["kube-system / cluster DNS"]
    DNS["CoreDNS or DNS implementation"]
  end
  FE -->|"Allowed: UDP/TCP 53"| DNS
  FE -.->|"Denied egress without exception"| PE
~~~

### 4.1. Phased Test Matrix

| Flow | Baseline (No Policy) | After Default-Deny Ingress + Allow Frontend | After Adding Frontend Egress Restriction |
|---|---|---|---|
| frontend → api:80 | Allowed per default lab config | **Allowed** | **Allowed** |
| intruder → api:80 | Allowed per default lab config | **Blocked** at API ingress | **Blocked** |
| frontend → public-echo:80 | Allowed unless cluster has other policy | Allowed | **Blocked** by frontend egress |
| frontend → DNS:53 | Allowed per default lab config | Allowed per default egress | **Allowed if DNS rule matches real infra** |
| Other traffic into netpol-lab Pods | Depends on existing policies | Blocked by default unless allowed | Retains ingress restrictions |

The table describes **expectations when the CNI enforces NetworkPolicy** and the lab cluster has no overlapping controls. Kubernetes Services, load balancers, DNS, and other policies can influence outcomes, requiring live verification.

## 5. How Does NetworkPolicy Work?

### 5.1. Policies Select Pods, Not Services

A NetworkPolicy lives in a **namespace** and uses `spec.podSelector` to specify the **target Pods of that policy** inside that namespace. A Service may point to those Pods, yet standard Kubernetes NetworkPolicy **has no field to select a Service by name**.

Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-select-api
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
~~~

This object selects `app=api` Pods and **permits no ingress by itself**. Because it selects the Pods for ingress, they become **isolated for ingress**; ingress traffic is permitted only if another NetworkPolicy applies with a matching rule. Evaluating true semantics requires inspecting the **set of all policies** selecting the Pod, not just one YAML file.

### 5.2. Ingress and Egress Are Two Independent Directions

- A Pod is **isolated for ingress** if at least one policy selects it with `Ingress` in `policyTypes`.
- A Pod is **isolated for egress** if at least one policy selects it with `Egress` in `policyTypes`.
- If unisolated in a given direction by policy, **NetworkPolicy does not restrict that direction**, though external firewalls/CNIs might.
- For Pod→Pod traffic, when both ends are policy-isolated, connectivity requires **source egress AND destination ingress to allow**. Policies do not create overriding deny rules.
- Rules combine via **additive union**: if any allow rule across applicable policies matches in a direction, that direction is permitted.
- Policies control primarily at **L3/L4** (addresses/labels, protocols, ports); the standard API does not inspect URLs, HTTP methods, app identities, or packet payloads.

### 5.3. Understanding Default Deny Accurately

~~~yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

`podSelector: {}` matches **all Pods in that namespace**, not the entire cluster. `ingress: []` means no allow rules in this policy. However, if another policy selects the same Pods and permits ingress, **ingress remains permitted**. Therefore, “default deny” is not an unbreakable deny override.

Similarly:

~~~yaml
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

When applying a sample egress isolation policy, add allows for necessary DNS/API/monitoring traffic; applying it prematurely can cut off name resolution or dependency communication.

## 6. Preparing the Lab with kubectl

Commands below illustrate terminal execution with `kubectl`. On Windows PowerShell, quoting and shell invocation differ; **all YAML files can be saved directly and applied via `kubectl apply -f`**.

### 6.1. Confirm Context and Namespaces

~~~bash
kubectl config current-context
kubectl cluster-info

# Run ONLY after confirming the exact lab cluster and permissions.
kubectl create namespace netpol-lab
kubectl create namespace netpol-external

# Helpful for tracking and demonstrating namespaceSelector.
kubectl label namespace netpol-lab purpose=networkpolicy-lab
kubectl label namespace netpol-external purpose=networkpolicy-external

kubectl get namespaces --show-labels
~~~

If either namespace already exists from a prior lab or another team, **do not run namespace deletion cleanup**. Pick fresh namespace names per organization policy or confirm with the owner.

### 6.2. Create the API and Clients

~~~bash
# Demo API is Nginx; Deployment automatically applies label app=api.
kubectl -n netpol-lab create deployment api --image=nginx:stable-alpine
kubectl -n netpol-lab expose deployment api --name=api \
  --port=80 --target-port=80

# Two BusyBox Pods generate requests from distinct network identities.
kubectl -n netpol-lab run frontend --image=busybox:1.36 \
  --restart=Never --labels="app=frontend" \
  --command -- sleep 36000

kubectl -n netpol-lab run intruder --image=busybox:1.36 \
  --restart=Never --labels="app=intruder" \
  --command -- sleep 36000

# Egress-blocking test endpoint sits in a separate namespace, NOT the Internet.
kubectl -n netpol-external create deployment public-echo \
  --image=nginx:stable-alpine
kubectl -n netpol-external expose deployment public-echo \
  --name=public-echo --port=80 --target-port=80

kubectl -n netpol-lab rollout status deployment/api --timeout=120s
kubectl -n netpol-external rollout status deployment/public-echo --timeout=120s
kubectl -n netpol-lab wait pod/frontend --for=condition=Ready --timeout=120s
kubectl -n netpol-lab wait pod/intruder --for=condition=Ready --timeout=120s
~~~

A Pod might take longer to pull images, be rejected by admission policies, or fail scheduling; if commands fail, inspect Pod status first rather than **blaming NetworkPolicy**.

~~~bash
kubectl -n netpol-lab get pods -o wide --show-labels
kubectl -n netpol-lab get svc,endpoints
kubectl -n netpol-external get pods,svc -o wide
kubectl -n netpol-lab get networkpolicy
~~~

If the namespace already has policies applied by a cluster governance system, the baseline may differ. Never delete platform policies to make the exercise easier; use an isolated lab or coordinate with the owner.

## 7. Verifying the Baseline Before Adding Policies

Before changing policies, verify at least three flows:

~~~bash
# frontend can call API via Kubernetes Service.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null http://api

# intruder can also call API while no restricting policy exists.
kubectl -n netpol-lab exec intruder -- \
  wget -q -T 3 -O /dev/null http://api

# frontend calls cross-namespace endpoint.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null \
  http://public-echo.netpol-external.svc.cluster.local

# Verify DNS independently of HTTP.
kubectl -n netpol-lab exec frontend -- nslookup api
~~~

With `wget -O /dev/null`, exit code **0** indicates a successful request; failures can stem from DNS, routing, app readiness, or NetworkPolicy. Do not assume every timeout is policy blocking.

### 7.1. What Should Be Recorded?

| Field | Example Record |
|---|---|
| Test phase | `baseline` |
| Cluster/namespace | Verified lab context, `netpol-lab` |
| Source Pod/labels | `frontend`, `app=frontend` |
| Destination | `api.netpol-lab.svc.cluster.local:80/tcp` |
| Outcome | Success, DNS error, connection refused, timeout |
| Timestamp | UTC, time Pods/Services/Policies were created |
| Artifact | Command, `kubectl get`, app logs, policy list |
| Limitations | CNI/Service NAT and other policies may affect results |

Recording **before/after** is essential. If the baseline already blocked intruder or the cross-namespace endpoint, you cannot credit the new policy for subsequent blocks.

## 8. Step 1 — Default Deny Ingress in the Lab Namespace

Create `01-deny-ingress.yaml` on your lab machine (illustrative filename, not a file inside the lesson module):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-default-deny-ingress
  namespace: netpol-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Apply and inspect results:

~~~bash
kubectl apply -f 01-deny-ingress.yaml
kubectl -n netpol-lab get networkpolicy
kubectl -n netpol-lab describe networkpolicy lab-default-deny-ingress

# Expected with an enforcing CNI: both requests to API fail.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null http://api

kubectl -n netpol-lab exec intruder -- \
  wget -q -T 3 -O /dev/null http://api
~~~

**Analysis:** the policy selects all Pods in `netpol-lab` and isolates ingress; with no ingress allow rule for API, HTTP to API is blocked. It **does not block default egress** of frontend/intruder. Note that it also isolates ingress to frontend, intruder, and any other Pods in the namespace—an important consequence if applied mistakenly in production.

If requests still succeed, check: does the CNI enforce policies, is the policy in the right namespace, do Pods match selectors, does another policy allow ingress, or is traffic traversing a path outside NetworkPolicy coverage?

## 9. Step 2 — Allow Only frontend to Connect to API

Create `02-allow-frontend-api.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 80
~~~

~~~bash
kubectl apply -f 02-allow-frontend-api.yaml
kubectl -n netpol-lab get networkpolicy
kubectl -n netpol-lab describe networkpolicy allow-frontend-to-api

# Expected: succeeds.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null http://api

# Expected: fails.
kubectl -n netpol-lab exec intruder -- \
  wget -q -T 3 -O /dev/null http://api
~~~

### 9.1. Read the Manifest by Role

- `metadata.namespace: netpol-lab`: policy applies only within this namespace.
- `spec.podSelector.matchLabels.app: api`: **receiving** Pods targeted by the policy.
- `ingress[].from[].podSelector.matchLabels.app: frontend`: only source Pods carrying this label **in the same namespace**, since no `namespaceSelector` is given.
- `ports[].port: 80`, `protocol: TCP`: restricts the allowed port.
- `lab-default-deny-ingress` remains present. The new allow rule **opens one targeted exception** for API without “overwriting” or disabling default deny elsewhere.

**Important point:** the Pod name `frontend` is not a security identity in NetworkPolicy; **the label `app=frontend` is the selection condition**. If an untrusted account can create/edit Pods or labels to claim `app=frontend`, label-based policies can be bypassed. Enforce RBAC and admission policies protecting workload/label creation alongside NetworkPolicy.

### 9.2. When Is This Rule Insufficient?

If `api` switches to port 8080, a port-80 rule stops permitting traffic. If frontend moves to another namespace, a standalone `podSelector` will not match it. If frontend has an egress policy blocking TCP/80, API ingress allow alone is insufficient. Always verify **both directions** along the path.

## 10. Step 3 — Restrict Frontend Egress

At this stage, API ingress is restricted, yet `frontend` can still reach `public-echo` in the other namespace while its egress is unisolated. We apply default deny egress **only to frontend**, then add an allowlist.

### 10.1. Inspect Cluster DNS Configuration

Before writing the DNS rule, check:

~~~bash
kubectl -n netpol-lab exec frontend -- cat /etc/resolv.conf

# Verify DNS Pod names, labels, and services in the actual cluster.
kubectl -n kube-system get pods --show-labels
kubectl -n kube-system get services

# Check namespace labels for namespaceSelector.
kubectl get namespace kube-system --show-labels
~~~

For example, many clusters run CoreDNS in `kube-system` with Pod label `k8s-app=kube-dns` and namespace label `kubernetes.io/metadata.name=kube-system`. **Not every cluster matches this**: some use NodeLocal DNSCache, specialized CNIs, custom labels, or external DNS services. Replace the rule below with the **exact verified target** confirmed by the platform owner rather than opening “all UDP/53 cluster-wide” for convenience.

### 10.2. First: Apply Egress Deny to Frontend

Create `03-deny-frontend-egress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-frontend-egress
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress: []
~~~

~~~bash
kubectl apply -f 03-deny-frontend-egress.yaml

# With egress denied, HTTP to API and DNS should fail.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null http://api
~~~

**Never pause at this state in production.** This step intentionally breaks connectivity **only in the test environment** to observe impact. Existing established flows may not drop immediately depending on the CNI; test with **new connections** and wait for policy convergence.

### 10.3. Add Only the Necessary Egress Rules

Create `04-allow-frontend-egress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    # Allow frontend to call API Pods in the same namespace.
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 80

    # DNS: ONLY accurate if these labels match the cluster's CoreDNS.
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
~~~

Key takeaways:

- `podSelector: app=frontend` in `spec` selects the **source Pod whose egress is constrained**.
- First rule permits TCP/80 egress to **API Pods labeled app=api** in the same namespace.
- Second rule permits UDP/TCP 53 to DNS Pods matching **both the namespace and Pod labels**.
- No rule exists for `public-echo`, so egress to the unlisted test Pod is blocked.
- `deny-frontend-egress` remains in place; `allow-frontend-egress` adds **allow exceptions** because policies are additive. Standard NetworkPolicy has no higher-precedence `deny` syntax.

~~~bash
kubectl apply -f 04-allow-frontend-egress.yaml
kubectl -n netpol-lab get networkpolicy
kubectl -n netpol-lab describe networkpolicy allow-frontend-egress

# Expected if DNS rule matches: DNS resolves.
kubectl -n netpol-lab exec frontend -- nslookup api

# Expected: frontend calls API successfully via Service.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null http://api

# Expected: egress to public-echo FAILS.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null \
  http://public-echo.netpol-external.svc.cluster.local
~~~

If the last request fails, check DNS resolution of `public-echo` before concluding egress blocked the connection. A cleaner test **verifies DNS first, then tests TCP to an authorized lab Pod IP** using tools/flow logs to separate name-resolution issues from policy drops.

### 10.4. Why Do DNS Rules Sometimes Fail?

- Real DNS Pods use a label other than `k8s-app=kube-dns`.
- Pods hit NodeLocal DNSCache on a link-local/node IP instead of CoreDNS Pods directly.
- CNI evaluates policy pre- or post-Service DNAT differently than expected, or DNS services translate addresses.
- Only UDP/53 was allowed while a query used TCP/53 (large responses, truncation, policy).
- HostNetwork, node-level resolvers, or cloud DNS bypass the two selectors in the example.
- `kube-system` lacks or cannot use `kubernetes.io/metadata.name` as assumed, or cluster-level policies overlap.

**Never fix by allowing all egress.** Trace the exact DNS endpoint and path via `resolv.conf`, DNS services/Pods, CNI flow logs, and the cluster owner. Some environments require `ipBlock` policies to specific DNS IPs or CNI-specific features; evaluate Service NAT, IP stability, and trust limits first.

## 11. Step 4 — Test Cross-Namespace Allow Then Revoke

Objective: demonstrate cross-namespace selectors and NetworkPolicy additivity.

Currently, `frontend` is egress-isolated and cannot reach `public-echo`. Suppose an **approved** business workflow requires frontend to call that service. Create `05-allow-external-demo.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-external-demo
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              purpose: networkpolicy-external
          podSelector:
            matchLabels:
              app: public-echo
      ports:
        - protocol: TCP
          port: 80
~~~

~~~bash
kubectl apply -f 05-allow-external-demo.yaml

# Expected: frontend can call public-echo after the extra policy.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null \
  http://public-echo.netpol-external.svc.cluster.local

# Revoke the exception after testing:
kubectl -n netpol-lab delete networkpolicy allow-frontend-external-demo

# Expected: new connections to public-echo are blocked again.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null \
  http://public-echo.netpol-external.svc.cluster.local
~~~

**Analysis:** ingress at destination `netpol-external` is unrestricted by default in the lab since no NetworkPolicy selects Pods there; only frontend egress permission was needed here. If the target namespace enforces ingress policies, both sides must be checked. Never grant cross-namespace exceptions merely because DNS resolves a service name.

### 11.1. YAML Trap: AND vs. OR

Inside a `to` or `from` block, two selectors on the **same peer list item** mean **AND**: the Pod must reside in a matching namespace AND carry matching labels.

~~~yaml
# AND: Pod app=public-echo inside namespace purpose=networkpolicy-external
to:
  - namespaceSelector:
      matchLabels:
        purpose: networkpolicy-external
    podSelector:
      matchLabels:
        app: public-echo
~~~

Placing them as **two separate list items** means **OR**, potentially widening access dramatically:

~~~yaml
# OR: ALL pods in the selected namespace,
# OR pod app=public-echo in the SAME namespace as this policy.
to:
  - namespaceSelector:
      matchLabels:
        purpose: networkpolicy-external
  - podSelector:
      matchLabels:
        app: public-echo
~~~

These two forms differ solely by **indentation and a YAML hyphen**, despite looking nearly identical. Always review rendered/applied diffs and test an **unauthorized** client/target to catch overly broad rules.

## 12. Post-Policy Test Matrix

Keeping the four base policies (`lab-default-deny-ingress`, `allow-frontend-to-api`, `deny-frontend-egress`, `allow-frontend-egress`) and after deleting policy 5:

| Test ID | Source | Destination | Expected | Reason |
|---|---|---|---|---|
| T01 | frontend | api:80 | **ALLOW** | Source egress and target ingress both have matching rules |
| T02 | intruder | api:80 | **DENY** | Target API has isolated ingress and no allow for intruder |
| T03 | frontend | CoreDNS:53 | **ALLOW** if DNS labels/path match | Frontend has explicit DNS allow |
| T04 | frontend | public-echo:80 | **DENY** | Frontend has isolated egress and no allow for this target |
| T05 | intruder | public-echo:80 | Usually **ALLOW** | Intruder lacks egress isolation; target has no ingress policy |
| T06 | frontend | api:81 | **DENY** | No egress allow for TCP/81 and API ingress opens only port 80 |
| T07 | frontend | api:80 after removing allow-frontend-to-api | **DENY** | Default-deny ingress remains active |
| T08 | frontend | api:80 after restoring allow policy | **ALLOW** | Proper allow restored |
| T09 | guest/any other namespace | api:80 | **DENY** unless another policy exists | No ingress allow for sources outside frontend |

Results depend on CNI, actual sources/destinations, other active policies, and Service/Pod routing. Run T01–T06 before T07–T08 because deleting an allow rule intentionally disrupts connectivity in the lab.

### 12.1. Measuring by Exit Code and Error Output

~~~bash
# Do not rely solely on looking for "blocked" in app logs.
# Exit code 0 typically indicates request success.
kubectl -n netpol-lab exec frontend -- \
  wget -q -T 3 -O /dev/null http://api

kubectl -n netpol-lab exec intruder -- \
  wget -q -T 3 -O /dev/null http://api

kubectl -n netpol-lab exec frontend -- nslookup api

# List active policies by namespace.
kubectl -n netpol-lab get networkpolicy -o wide
~~~

You may also inspect **direct Pod IPs** when suspecting DNS errors, noting Pod IPs change on restarts and Service paths may involve NAT differing from direct Pod IPs. Record both Service name and Pod IP during testing without conflating the two.

### 12.2. Why Are Negative Tests Needed?

Testing only `frontend → api` succeeding can hide an overly broad policy—such as allowing every Pod in the namespace or every port. **Negative tests** verify connections that must fail: `intruder → api`, `frontend → public-echo`, and `frontend → disallowed API port`. This provides far stronger proof than inspecting YAML alone.

## 13. Semantics Analysis and Common Pitfalls

### 13.1. A NetworkPolicy Does Not “Deny” by Rule Order

Standard NetworkPolicy uses an **allowlist** model. There is no traditional firewall precedence where a `default-deny` policy beats an `allow-all` policy. If another controller or IaC stack adds an overly broad allow policy, connectivity opens right back up.

**Operational consequence:** use RBAC/admission policies/GitOps to control who can create broad policies and monitor drift, never treating `default-deny` as an unbreakable final barrier.

### 13.2. Selector Labels Are Selection Criteria, Not Strong Identity

A Pod labeled `app=frontend` does not prove it came from the trusted frontend workload. Anyone permitted to create Pods in the same namespace can attach that label. Therefore, maintain:

- Tight namespace ownership and `create/patch pod/deployment` RBAC.
- Policies governing image provenance, service accounts, and admission.
- Separate namespaces across trust groups, restricting rights to edit namespace labels.
- Application-layer identity (mTLS, tokens, RBAC) for sensitive services.

NetworkPolicy reduces reachability; it **does not replace API authentication/authorization**.

### 13.3. Easy-to-Confuse Source/Destination Namespaces

- `spec.podSelector` selects Pods only within the policy's own namespace.
- `from[].podSelector` or `to[].podSelector` alone selects Pods only in **the same namespace as the policy**.
- `namespaceSelector` alone selects all Pods in matching namespaces.
- `namespaceSelector` + `podSelector` in the **same list item** selects matching Pods inside matching namespaces.
- You cannot reference a `Service name` directly in standard NetworkPolicy. Select Pods/namespaces, or IP/CIDR where appropriate.

### 13.4. Ingress/Egress Policies Do Not Equal a System-Wide Firewall

Standard NetworkPolicy is not an arbitrary packet filter for hosts, node management interfaces, the Kubernetes API, L7 service meshes, network appliances, or every Internet egress path. Traffic involving nodes, `hostNetwork` Pods, Service DNAT, overlays, or external endpoints has CNI-dependent semantics.

**Never claim** a single applied policy blocks host access or all external IPs. Consult CNI docs, test live, and pair with node firewalls, cloud SGs/NACLs, identity, and control-plane policies.

### 13.5. `ipBlock` Must Be Used Carefully

`ipBlock.cidr` fits external IPs/CIDRs with stable addresses and clear ownership, such as an external DNS endpoint. Avoid using `ipBlock` by default for Pod IPs or Service ClusterIPs across arbitrary CNIs: pre/post-DNAT/SNAT behavior, IP churn, and plugin implementations can cause mismatches.

Prefer Pod/namespace selectors for reliably labeled Kubernetes workloads, using `ipBlock` only for appropriate IP targets verified against plugin behavior and live tests.

## 14. Verifying CNI Enforcement and DNS

If `kubectl apply` succeeds without errors yet test results contradict expectations, troubleshoot systematically instead of adding allow-all rules.

### 14.1. Diagnostic Flow

~~~mermaid
flowchart TD
    A["Test diverges from expectation"] --> B{"Pods/Services ready?"}
    B -->|"No"| C["Fix scheduling, image, endpoints, app readiness"]
    B -->|"Yes"| D{"DNS resolves properly?"}
    D -->|"No"| E["Check resolv.conf, CoreDNS labels/path, NodeLocal DNS"]
    D -->|"Yes"| F{"CNI enforces NetworkPolicy?"}
    F -->|"No or unclear"| G["Verify CNI/plugin & run controlled deny test"]
    F -->|"Yes"| H["Inspect ALL policies selecting source/destination"]
    H --> I["Compare selectors, namespaces, ports, ingress+egress"]
    I --> J["Check Pod IP vs Service/NAT, logs/flows"]
    J --> K["Fix root cause, retest allow+deny"]
~~~

### 14.2. Specific Questions

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Default deny ingress does not block | CNI does not enforce, wrong selector, another allow policy | Check CNI, `get netpol -o yaml`, deny test from right Pod |
| frontend blocked after allow ingress | Frontend egress still denied, DNS error, API Pod uses different port | Check both directions, DNS, endpoints, labels |
| `nslookup api` fails | DNS Pod/namespace labels mismatch, NodeLocal DNS, port 53 blocked | `resolv.conf`, CoreDNS labels, DNS flow |
| DNS resolves yet HTTP fails | Wrong API service/endpoints, TCP 80 blocked in ingress/egress | Test Pod IP in lab and inspect flow logs |
| intruder still reaches API | Another broad allow exists, ingress unenforced, alternate traffic path | List all policies, CNI telemetry, Pod labels |
| Egress to public-echo still succeeds | Policy misses frontend, allowed by another policy, CNI unenforced | Check Pod labels, policy union, test new connections |
| Request hangs until timeout | Policy drop, firewall drop, route/CNI, unresponsive app | Combine logs, metrics, scoped capture |
| Connection refused | No listener, proxy/app actively rejects, or network sends RST | Check Pod/service readiness, direct Pod IP |
| Outcome flips after Pod restart | IP/labels/endpoints changed, policy convergence, caching | Inspect Pod UID, labels, IP, and applied policies |

### 14.3. Useful Observability

When supported by the CNI, inspect flow records/metrics showing `FORWARDED`/`DROPPED` and policy verdicts; commands depend on Calico, Cilium, or platform. Also use:

~~~bash
kubectl -n netpol-lab get pods -o wide --show-labels
kubectl -n netpol-lab get svc,endpoints
kubectl -n netpol-lab get networkpolicy -o yaml
kubectl -n netpol-lab describe networkpolicy allow-frontend-to-api
kubectl -n netpol-lab logs deployment/api --tail=30
kubectl -n netpol-lab get events --sort-by=.lastTimestamp
~~~

**Limitation:** `kubectl describe networkpolicy` describes the Kubernetes API object, not guaranteed dataplane enforcement. Empty app logs could mean DNS, policy, firewall, routing, or workload failure. Cross-check multiple sources and record exact timestamps of changes.

## 15. What Standard NetworkPolicy Does Not Solve Alone

NetworkPolicy is one layer of defense-in-depth; it does not replace:

- **Authentication/authorization:** applications still need caller authentication, mTLS, RBAC, token scopes, and audit.
- **L7 policies:** `/admin` and `/health` on the same TCP/80 cannot be separated by standard L3/L4 rules.
- **Internet ingress:** cloud security groups, LBs, WAFs, Ingress/Gateways, and edge firewalls still apply.
- **Encryption in transit:** NetworkPolicy does not encrypt traffic; use TLS/mTLS and appropriate mechanisms.
- **Host security:** hostNetwork, kubelet, node firewalls, runtime hardening, and control-plane APIs require dedicated policies.
- **DNS security:** allowing TCP/UDP 53 does not police DNS tunneling, query payloads, DoH/DoT, or resolver trust.
- **IDS/IPS/NDR:** blocking unwanted flows helps, yet logging, detection, alert triage, and response remain needed.
- **Container security:** image scanning, admission, runtime sandboxing, pod security, secret management, and least privilege.
- **Multi-cluster:** policies in one namespace/cluster do not automatically protect traffic across other clusters.
- **CNI-specific extended NetworkPolicies:** some plugins offer L7/cluster-wide/deny CRDs; **never treat them as standard NetworkPolicy API** without verifying compatibility.

Thinking “we added NetworkPolicy so the network is secure” is just as flawed as blocking external Internet ports while ignoring lateral movement, APIs, and credentials.

## 16. Docker Compose: Container-Level Segmentation Without Kubernetes

**Docker Compose does not natively implement Kubernetes NetworkPolicy objects.** Still, you can reduce unnecessary connectivity using **isolated Docker bridge networks**, attaching containers only to needed networks and not publishing sensitive service ports to the host.

Illustrative `compose.yaml`:

~~~yaml
services:
  client:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 36000"]
    networks:
      - frontnet

  api:
    image: nginx:stable-alpine
    networks:
      - frontnet
      - backnet
    # Do not publish ports to the host unless required.

  database-sim:
    image: nginx:stable-alpine
    networks:
      - backnet

networks:
  frontnet: {}
  backnet:
    internal: true
~~~

Here, `client` and `api` share `frontnet`; `api` and `database-sim` share `backnet`. Because `client` is not attached to `backnet`, it has no default direct DNS/bridge path to `database-sim` over that network.

However, this **is not equivalent to a full ingress/egress allowlist NetworkPolicy**:

- Container `api` attached to both networks can talk to services on both; the app itself could proxy to database-sim.
- `internal: true` on backnet limits external routing from **that network**, yet a multi-homed container can still have an external path via frontnet.
- Host networking, port publishing, Docker daemon access, host routing/firewalls, and overlay networks create other reachability paths.
- There is no built-in Pod/namespace label logic or additive union semantics like NetworkPolicy.
- Fine-grained L3/L4 blocking requires host firewalls/nftables, orchestrator/SDN policies, or equivalent mechanisms applied with authority and rollback tests.

Illustrative check after starting with `docker compose up -d`:

~~~bash
# client can call api inside shared frontnet.
docker compose exec client wget -q -O /dev/null http://api

# client has no direct connection over backnet to database-sim.
# Failure may be DNS resolution failure because services share no network.
docker compose exec client wget -q -T 3 -O /dev/null http://database-sim

# Tear down Compose lab after testing.
docker compose down
~~~

Verify using both network inspection and live connectivity checks rather than treating DNS lookup failure as proof of a firewall packet drop. Production containers/networks also require owners, image security, secret isolation, logging, and Docker daemon privilege governance.

## 17. Applying the Lab Model to Production

### 17.1. Recommended Rollout Process

1. **Inventory:** map namespaces, service owners, Deployments, labels, ports, flows to DNS/API/DB/monitoring/identity, Pod→node, and external dependencies.
2. **Measure baseline:** gather netflow/eBPF telemetry/app logs, Service endpoints, and true sources/destinations; classify valid vs. invalid traffic.
3. **Design allowlist:** derive from required behavior rather than blindly copying every observed connection, which may include noisy or malicious traffic.
4. **Start small:** test in a lab, staging namespace, or controlled Pod group, accounting for rollouts and CNI enforcement.
5. **Add allows before denies when feasible:** test both valid and invalid paths, especially DNS, metrics, sidecars, health probes, and external APIs.
6. **Apply controlled isolation:** apply namespace/group default-deny only after verifying dependencies and rollback.
7. **Monitor:** track app connections, DNS errors, retry storms, client latency, packet drops, CNI verdicts, and SIEM/IDS.
8. **Expand in waves:** canary/waves by app, namespace, team, and failure domain; record applied policy versions and rollback plans.
9. **Governance:** protect policy/label edit rights, require independent code reviews, policy-as-code, admission guardrails, and drift monitoring.
10. **Continuous operations:** update allowlists as services evolve, audit exceptions/TTLs, and verify coverage of new workloads.

**Avoid enforcing default-deny before mapping DNS, metadata services, credential refresh, or telemetry flows.** An app may keep returning HTTP 200 for minutes and then crash once tokens expire because renewal was blocked by policy.

### 17.2. GitOps and Controlled Approvals

Keep policies in a controlled repository; each PR should state:

- Namespace, Pod selector, dependency/port, owner, and business justification.
- Negative tests and baseline tests executed in staging.
- Special review for broad rules such as `0.0.0.0/0`, `namespaceSelector: {}`, or `podSelector: {}`.
- Version/hash of approved artifacts and deployment results.
- Exception expiry, rollback reference, and service owner sign-off.

Change authors should not self-approve high-risk policies. Alongside GitOps, alert on **direct edits via kubectl or cloud consoles** if permissions are not fully locked down.

## 18. Case Study: Preventing Lateral Access to an Internal API

### 18.1. Hypothetical Context

An application team runs a `payments` namespace containing frontend, API, and processing jobs. A misconfigured job container repeatedly attempts connecting to other services in the namespace. Cloud security groups protect VPC ingress yet do not sufficiently restrict Pod-to-Pod traffic inside the cluster.

The team decides to apply NetworkPolicy following the lab pattern:

- Default-deny ingress for the API Pod and sensitive Pods.
- Allow frontend→API traffic on the exact port.
- For frontend, limit egress to API, DNS, and approved dependencies.
- Open dedicated policies for monitoring/probes matching actual source paths.
- Monitor drift/policy verdicts and test from a non-frontend Pod.

### 18.2. Why Should Lab Examples Not Be Copied Verbatim to Production?

- Label `app=frontend` may not reflect genuine identity if other workloads can set that label.
- API may need ingress from load balancers/mesh gateways, monitoring, or background workers.
- Frontend may need egress to IdP, secrets service, database proxy, or upstream APIs.
- CoreDNS policies differ if using NodeLocal DNS or another CNI.
- Rollouts, health probes, active connections, and Service NAT introduce differences.
- Production namespaces may already hold policies with additive semantics or CNI-specific CRDs.

### 18.3. Verification Criteria

| Requirement | Test |
|---|---|
| Frontend to API | Legitimate requests succeed within SLO |
| Job/intruder to API | Requests rejected by policy at the dataplane |
| DNS/API dependencies | Resolution and critical flows operate steadily |
| No unplanned cross-namespace exposure | Negative tests from Pods in other namespaces |
| Complete logging | CNI flow verdicts and app metrics correlated in UTC |
| No bypass via label spoofing | RBAC/admission restricts label/Pod creation |
| Safe rollback | Ability to restore service without opening all connectivity |
| No impact on other services | Error rates/latency/alerts meet before/after thresholds |

Success is not merely “a request timed out”, but **blocking unnecessary paths while preserving valid paths with operational evidence**.

## 19. Lab Cleanup and Rollback

Once finished, clean up only the resources you created **in lab namespaces under your control**. Fastest cleanup when both namespaces were created **solely for this lesson**:

~~~bash
kubectl delete namespace netpol-lab
kubectl delete namespace netpol-external
~~~

**Warning:** deleting a namespace removes **all namespaced resources** inside, not just this lesson's Pods/Policies. Run only after confirming both namespaces are dedicated solely to the lab and contain no one else's data/resources.

If namespaces are shared, delete instead by **exact resource name** after verifying:

~~~bash
# Delete ONLY lab-created resources inside namespace netpol-lab.
kubectl -n netpol-lab delete networkpolicy \
  lab-default-deny-ingress \
  allow-frontend-to-api \
  deny-frontend-egress \
  allow-frontend-egress \
  --ignore-not-found

kubectl -n netpol-lab delete pod frontend intruder --ignore-not-found
kubectl -n netpol-lab delete deployment api --ignore-not-found
kubectl -n netpol-lab delete service api --ignore-not-found

# Second namespace:
kubectl -n netpol-external delete deployment public-echo --ignore-not-found
kubectl -n netpol-external delete service public-echo --ignore-not-found
~~~

If you tested `allow-frontend-external-demo`, make sure it was deleted or included in cleanup. In production, **never blindly delete default-deny** to recover, as that opens all unrestricted connections; roll back the exact offending change with approval.

### 19.1. Post-Cleanup Verification

~~~bash
kubectl -n netpol-lab get all
kubectl -n netpol-lab get networkpolicy
kubectl -n netpol-external get all
~~~

If namespaces were deleted, queries return `NotFound`—which is expected. If namespaces remain, confirm the specific resources disappeared while non-lab workloads stay untouched.

## 20. Lab Acceptance Checklist

### Preparation

- [ ] Context and cluster confirmed as lab; operations stay in permitted scope.
- [ ] CNI genuinely enforces Kubernetes NetworkPolicy rather than merely accepting API objects.
- [ ] Namespaces, Pod labels, and Services created properly without overwriting existing resources.
- [ ] Baseline recorded for frontend→api, intruder→api, frontend→public-echo, and DNS.

### Execution

- [ ] `lab-default-deny-ingress` covers the namespace and blocks unpermitted ingress.
- [ ] `allow-frontend-to-api` opens only TCP/80 from `app=frontend`.
- [ ] Intruder still cannot call API after adding allow.
- [ ] Frontend has isolated egress and accurate allows for API + DNS per cluster config.
- [ ] Frontend cannot call `public-echo` without an egress exception.
- [ ] Cross-namespace policy places `namespaceSelector` and `podSelector` in the **same list item**.
- [ ] Allow/deny test outcomes are not confused with DNS faults, app readiness, or unsupported CNI.

### Operations

- [ ] Recorded UTC timestamps, commands, image/tags, CNI type, namespaces, labels, and test outcomes.
- [ ] Reconciled policy objects against live traffic/flow logs.
- [ ] Understood additive union semantics, ingress/egress directionality, and L3/L4 limits.
- [ ] Identified risks of label spoofing/RBAC, NodeLocal DNS, Service NAT, hostNetwork, and out-of-scope policies.
- [ ] Cleanup removed only lab resources without touching others' workloads.
- [ ] Documented how to translate lab outcomes into approved production changes with canary and rollback.

## 21. Self-Check Questions

**1. Why does creating a NetworkPolicy with `kubectl apply` succeeding not yet prove traffic is blocked?**

Because the Kubernetes API stores the object while the **CNI/plugin must enforce it** in the dataplane. You need controlled tests from permitted/forbidden Pods and policy-engine inspection.

**2. Which Pods does `podSelector: {}` inside a policy in `netpol-lab` select?**

It selects **all Pods in that namespace**, not all Pods across the entire cluster.

**3. Both default-deny ingress and an allow ingress from frontend to API exist. Does default deny always win?**

No. Standard NetworkPolicy is an **additive union of allow rules**. API accepts traffic matching the allow policy; other sources without allow remain blocked.

**4. Frontend is allowed into API's ingress, yet frontend itself has egress deny. Can it call API?**

Not necessarily. Pod→Pod paths require **source egress and destination ingress both permitted** when isolated in those directions. Add frontend egress allows to API and to DNS if using Service names.

**5. Why allow both UDP and TCP 53 for DNS when appropriate?**

DNS typically uses UDP yet may fall back to TCP for larger responses/truncation or policy reasons. Verify your cluster's actual DNS path and policy.

**6. Why can putting `namespaceSelector` and `podSelector` as two separate items be dangerous?**

Two items form an **OR**, granting far broader access than putting both selectors inside one item (**AND**).

**7. Can you use a Kubernetes Service's `metadata.name: api` as a `podSelector`?**

No. NetworkPolicy selects Pods by labels; a Service is a routing abstraction pointing to Pods and cannot be selected directly in standard Kubernetes NetworkPolicy.

**8. Why are negative tests required?**

Because a legitimate request succeeding does not prove rules aren't overly broad. You must test intruder→api, frontend→unauthorized destination, and disallowed ports to catch segmentation gaps.

**9. Does setting `app=frontend` sufficiently prove a source is the trusted app?**

No. Labels can be set by anyone authorized to create/edit Pods. Use RBAC/admission to protect workload identity plus application-layer authentication.

**10. Why might a CoreDNS Pod-selector rule fail on another cluster?**

DNS Pod labels, namespaces, NodeLocal DNSCache, NAT paths, and CNIs vary. Check `resolv.conf`, actual DNS endpoints, and flows before writing policy.

**11. Is a Docker bridge network equivalent to NetworkPolicy?**

No. It separates network connectivity domains yet lacks full Pod/namespace/port allowlist semantics like Kubernetes NetworkPolicy. Account for host firewalls, port publishing, multi-homed containers, and Docker daemon privileges.

**12. Should production errors be fixed by deleting the default-deny policy?**

Not by default. Deleting default-deny can expose numerous unintended flows. Identify the wrongly blocked flow and add a narrow allow or perform a controlled rollback per approved change.

---

**Takeaway:** the **adding network policy for containers or Kubernetes** lab illustrates a fundamental network architecture principle: **restrict unnecessary flows by default, permit only purposeful connections, test both permitted and forbidden cases, and verify runtime state**. Kubernetes NetworkPolicy is a valuable microsegmentation layer when enforced by the CNI, yet must work alongside IAM/RBAC, TLS/mTLS, DNS, cloud firewalls, monitoring, GitOps, and operational processes to protect containers effectively.
