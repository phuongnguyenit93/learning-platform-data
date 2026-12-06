# Verifying Policies Using Both Allowed Flows and Flows That Must Be Blocked

## 1. Problem: a timed-out request alone does not prove NetworkPolicy works

A Deployment runs an internal API on Kubernetes. Operations creates a `NetworkPolicy` intended to let only `frontend` access the API on TCP port 80. A tester calls from another client, sees `wget` time out, and reports that the policy blocked it successfully.

However, if the API has no Ready Pods, DNS is broken, the backend is not listening on the port, the client image is broken, or the CNI is not ready, the request also times out **before any policy exists**. Conversely, testing only from `frontend` and getting HTTP 200 does not prove unauthorized clients are blocked.

A valid verification must simultaneously confirm:

- **Allowed flow (positive test)** still works properly after applying the policy.
- **Disallowed flow (negative test)** is blocked within the expected network scope.
- **Control test** proves the client, server, port, and other network paths still work.
- **Pre-change baseline** showed the flow to be blocked was previously able to connect, ruling out pre-existing failures.
- **Actual enforcement source** is a NetworkPolicy-capable CNI/network plugin, not merely the existence of YAML in the API server.

This lesson belongs to the **NetworkPolicy** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, connecting Pods, Deployments, Services, cluster networking, scheduling, RBAC, and operating workloads by desired state with safe monitoring and troubleshooting.

### Objectives

After this lesson, you can:

1. Explain how NetworkPolicy selects Pods and why the CNI must support enforcement.
2. Distinguish **ingress** and **egress** isolation, the role of each connection endpoint, and the union of allow rules.
3. Accurately read `podSelector`, `namespaceSelector`, `ipBlock`, `ports`, and AND/OR across `NetworkPolicyPeer` items.
4. Design a **test matrix**: source, destination, protocol/port, expected outcome, baseline, positive/negative controls.
5. Deploy a four-Pod lab: two nginx backends and two BusyBox clients, with dedicated labels and addresses.
6. Verify an ingress policy restricting sources to one backend and an egress policy restricting destinations of one client.
7. Avoid false positives caused by DNS, Service ClusterIP/NAT, application HTTP errors, `kubectl exec` errors, or unready Pods.
8. Build a runbook and CI/CD criteria for policies without disrupting production namespaces.

> **Safety boundary:** The lab uses only a dedicated new namespace `policy-verification-lab`. Do not replace the CNI, do not modify policies in `kube-system` or production namespaces, do not create `privileged`/`hostNetwork` Pods, do not flood traffic, and do not probe networks outside lab scope. `default-deny` policies in the theory section **must not be applied** to shared namespaces.

## 2. NetworkPolicy is a declarative API, not a self-running firewall

`NetworkPolicy` is a namespaced Kubernetes resource describing L3/L4 connections allowed to or from selected Pods. The Kubernetes API server accepts and stores the configuration; turning allow rules into datapath filtering is handled by a **NetworkPolicy-supporting network plugin/CNI**.

```mermaid
flowchart LR
  USER["Deployer"] --> API["Kubernetes API: NetworkPolicy"]
  API --> AGENT["CNI / policy controller"]
  AGENT -. "programs datapath" .-> FILTER["L3/L4 enforcement on node"]
  SRC["Source Pod"] --> FILTER
  FILTER --> DEST["Destination Pod"]
  OBS["CNI flow metrics/logs"] -. "observes" .-> FILTER
```

### 2.1. Conditions for a policy to take effect

- The Kubernetes API has `kind: NetworkPolicy` and the object is in the right namespace.
- Source/target Pods have labels and fall within the intended policy scope.
- The installed CNI supports **Kubernetes NetworkPolicy enforcement** on the tested datapath.
- No other policy already granted permissions allowing the flow meant to be blocked.
- Traffic is generated from normal Pods, not confused with `kubectl port-forward`, `hostNetwork`, or special node-to-Pod paths.

`kubectl apply` succeeding **does not validate** any of the above. Standard NetworkPolicy usually **has no status condition** certifying rules were programmed by the CNI; you must test real traffic and observe the plugin where possible.

### 2.2. What does NetworkPolicy protect?

| Capability | Standard NetworkPolicy | What NOT to infer |
| --- | --- | --- |
| Select workloads | Pod labels in policy namespace | Directly selects Deployment objects or Kubernetes users |
| Select peers | Pod labels, namespace labels, IP CIDRs | FQDN domains or ServiceAccount identities natively |
| Select directions | Ingress into Pod, egress from Pod | Firewall-style rule ordering where “deny beats allow” |
| Select protocols | TCP, UDP, SCTP, and ports per API/CNI | HTTP paths, JWT claims, gRPC methods |
| Scope | Traffic on supported Pod datapaths | All traffic of nodes, VMs, container runtime, `hostNetwork` |
| App protection | Reduces unauthorized connectivity between workloads | Replaces TLS/mTLS, authentication, or RBAC |

**NetworkPolicy ingress** refers to the direction of packets **entering a Pod**, not the `Ingress` resource used to route HTTP hostnames/paths. Service/Gateway/Ingress and NetworkPolicy solve different problems.

### 2.3. What if no policy selects a Pod?

Under standard NetworkPolicy, a Pod is usually **non-isolated** in ingress/egress if no policy selects it for that direction. The cluster may still block traffic via firewalls, cloud security groups, extended CNI policies, or network errors; thus “no NetworkPolicy present” does not guarantee connections will succeed.

## 3. Two independent directions: destination ingress and source egress

A connection from `client-a` to `api-b:80` must evaluate **both ends**:

```mermaid
flowchart LR
  C["Client A"] --> E{"Is A's egress allowed?"}
  E -->|No| D1["Blocked"]
  E -->|Yes or A not egress-isolated| I{"Is B's ingress allowed?"}
  I -->|No| D2["Blocked"]
  I -->|Yes or B not ingress-isolated| S["Server B: TCP 80"]
```

### 3.1. When is a Pod isolated?

A Pod is **ingress-isolated** when at least one NetworkPolicy selects it and `policyTypes` contains `Ingress`. From then on, only allowed ingress rules from policies selecting that Pod determine permitted flows.

Likewise, a Pod is **egress-isolated** when a policy selects it and applies `Egress`.

For example, client A is not egress-isolated, server B is ingress-isolated and allows only A: connection works. If you later add an egress policy on A that does not allow B, the connection fails even though the server still allows A ingress.

### 3.2. NetworkPolicies are additive, with no deny ordering

Suppose:

- Policy X allows `role=frontend` to API TCP 80.
- Policy Y allows `role=monitor` to the same API TCP 9090.

The allowed set is the **union** of matching rules. Another `default-deny` policy also selecting the API **does not disable** the allow rules of X/Y. There is no high-priority `deny` rule in standard Kubernetes NetworkPolicy.

When a negative test fails because the connection **still succeeds**, read every policy selecting source/destination in the relevant direction—not just the most recently applied policy.

### 3.3. Reply traffic and existing connections

For a newly allowed TCP connection, replies are normally handled by the datapath's connection-tracking/stateful semantics; you do not necessarily need a reverse policy just to allow TCP responses.

However, changing policies while keep-alive connections are active may not close old connections immediately across all CNIs. When verifying changes, open a **new connection**, allow reasonable propagation time, and check plugin docs regarding connection state.

## 4. Accurately understanding selectors, peers, and protocols

### 4.1. `spec.podSelector` selects Pods **governed by the policy**

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-deny
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
```

This policy selects **`app=api` Pods in namespace `apps`**. Because ingress isolation is active with no allow rules, ingress to those Pods is denied under NetworkPolicy enforcement.

`spec.podSelector: {}` means **all Pods in the NetworkPolicy's namespace**, not all Pods cluster-wide. Ensure labels exist in `Pod.metadata.labels`, typically via `Deployment.spec.template.metadata.labels` on controllers.

### 4.2. Standalone peer `podSelector` selects Pods in the same namespace

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 80
```

This snippet inside `spec` allows only source Pods carrying `role=frontend` **in the same namespace as the NetworkPolicy** to port 80 of target Pods selected by `spec.podSelector`.

### 4.3. `namespaceSelector` and `podSelector` **in one peer** is AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: store
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 80
```

Only `role=frontend` source Pods **inside namespaces with `team=store`** are allowed.

### 4.4. Two separate peer elements are OR

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: store
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 80
```

This case allows:

- All Pods belonging to namespaces with `team=store`, **or**
- All Pods carrying `role=frontend` in the policy's namespace.

The scope is broader than section 4.3. YAML indentation mistakes can turn an AND condition into OR and create an access-control hole.

### 4.5. Empty selectors are not the same as “no allow rules”

| Structure | Meaning |
| --- | --- |
| `spec.podSelector: {}` | Selects all Pods in the namespace holding the NetworkPolicy |
| `namespaceSelector: {}` in a peer | Selects all namespaces |
| `from: - {}` in an ingress rule | Peer is unrestricted by Pod/namespace/IP selectors |
| `ingress: []` with `policyTypes: [Ingress]` | Provides no ingress allow rules |
| `egress: []` with `policyTypes: [Egress]` | Provides no egress allow rules |

**`ingress: []` is deny in the isolated direction, while `ingress: - {}` typically allows all sources within rule scope.** Do not review these two expressions as equivalent.

### 4.6. `ipBlock` and NAT limits

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.128/25
    ports:
      - protocol: TCP
        port: 443
```

`203.0.113.0/24` is an **illustrative** CIDR, not a lab service address. `ipBlock` uses IP/CIDR and does not accept DNS hostnames. For internal Pods whose IPs change, prefer Pod/namespace selectors.

SNAT/DNAT ordering involving Service VIPs, LoadBalancers, and `ipBlock` can depend on the CNI; do not assume results when calling a Service ClusterIP always match direct Pod IP access.

### 4.7. Ports and protocols are not HTTP policies

```yaml
ports:
  - protocol: TCP
    port: 80
  - protocol: TCP
    port: 443
```

Standard NetworkPolicy only understands protocol/port per enforcement support; it does not distinguish `GET /health` from `POST /admin` when both use TCP 80. For L7 requirements, use app authentication/authorization, Gateway/service mesh, or organization-approved extended policies; do not assume NetworkPolicy performs HTTP path matching.

## 5. Default deny and risks of misuse

### 5.1. Default deny ingress (illustrative, do not apply)

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: illustrative-namespace
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

All Pods in the namespace become ingress-isolated. Other allow policies can still permit certain flows via union semantics.

### 5.2. Default deny egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: illustrative-namespace
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

**Dangerous when applied without planning:** DNS, databases, metrics, identity providers, webhooks, external APIs, or paths to the Kubernetes API may be blocked. Production deployment requires knowing all valid flows, preparing allow policies, and having rollback ready.

### 5.3. Isolating both directions

```yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This is only a descriptive **`spec` snippet**. Do not apply it to production or system namespaces during the lab.

### 5.4. Explicitly declaring `policyTypes`

Kubernetes has defaulting rules for `policyTypes` when omitted (typically including `Ingress`, and adding `Egress` if egress rules are present). Because this is easy to misread, **explicitly write `policyTypes`** in manifests and review `ingress`/`egress` separately.

## 6. Verification mindset: positive, negative, baseline, and controls

### 6.1. Five mandatory pieces of information for a test

Each test must specify:

1. Source: Pod name, namespace, labels, Pod IP, and whether `hostNetwork` is enabled.
2. Destination: Pod IP/Service, namespace, labels, port, and protocol.
3. Policy direction: destination ingress, source egress, or both.
4. Expectation: **ALLOW** or **DENY**, before/after policy timestamps.
5. Control: same source to another destination and/or another source to the same destination.

For HTTP, use **different response bodies between two backends** to confirm the request actually reached the intended target, instead of relying solely on exit code 0.

### 6.2. Lab model

```mermaid
flowchart LR
  CA["client-allowed\naccess=allowed"] -->|"ALLOW TCP 80"| P["web-primary\napp=web-primary"]
  CB["client-blocked\naccess=blocked"] -. "DENY TCP 80" .-> P
  CB -->|"ALLOW control"| O["web-other\napp=web-other"]
  CA -. "DENY after egress policy" .-> O
```

Result matrix:

| TCP 80 flow via Pod IP | Baseline without policy | After ingress policy | After ingress + egress |
| --- | --- | --- | --- |
| allowed → primary | PASS | PASS | PASS |
| blocked → primary | PASS | **DENY** | **DENY** |
| allowed → other | PASS | PASS | **DENY** |
| blocked → other | PASS | PASS | PASS |

If a flow already failed at baseline, **do not** use it as evidence that a new policy blocked it. If all flows fail after apply, that usually signals a broad environment/test breakage rather than an accurate policy.

### 6.3. Negative tests must rule out unrelated failures

A failed `wget` can result from:

- Client Pod not running or `kubectl exec` failing to execute.
- Server Pod NotReady or not listening on TCP 80.
- Wrong Pod IP/port used, or Service has no endpoints.
- DNS error or DNS egress blocked by policy.
- Another NetworkPolicy, firewall, or node issue.
- CNI not enforcing as expected.
- HTTP app returning 403/404, which differs from a network-layer drop.

Positive controls and baseline are required to tell these apart. If the client actually receives HTTP 403 **from the backend**, the connection reached an HTTP server; that does not prove NetworkPolicy blocked at L3/L4.

### 6.4. Do not substitute ping and port-forward as proof

ICMP does not belong to the TCP/UDP/SCTP set fully expressible by standard NetworkPolicy; a `ping` can succeed/fail under separate CNI/firewall rules.

`kubectl port-forward` uses the API server/kubelet administrative path and does not necessarily traverse the same datapath as **client Pod → server Pod**. Run HTTP/TCP tests from a regular Pod via `kubectl exec`.

## 7. Lab: two backends, two clients in a dedicated namespace

### 7.1. Prerequisites and safety

- An authorized **dev/lab** cluster, not production.
- At least one Ready Linux node able to pull `nginx:stable-alpine` and `busybox:1.36`.
- Permissions to create namespaces, Pods, ConfigMaps, Services, and NetworkPolicies in lab scope.
- CNI enforces NetworkPolicy as confirmed by the platform team. Knowing Kubernetes supports the API is **not enough**.
- Commands assume Bash and context `kind-lab-k8s`; replace with your confirmed real context.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Create the namespace only if it does not exist yet and is solely for the lab:

```bash
kubectl --context=kind-lab-k8s create namespace policy-verification-lab
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  auth can-i create pods
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  auth can-i create networkpolicies.networking.k8s.io
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies
```

If the namespace already exists, verify ownership, policies, and workloads before using it. Do not run subsequent commands in a shared namespace.

### 7.2. Creating backend HTML to distinguish exact targets

Save `np-lab-workloads.yaml` containing **two ConfigMaps, two server Pods, two client Pods, and two Services**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: primary-html
  namespace: policy-verification-lab
data:
  index.html: |
    PRIMARY BACKEND OK
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: other-html
  namespace: policy-verification-lab
data:
  index.html: |
    OTHER BACKEND OK
---
apiVersion: v1
kind: Pod
metadata:
  name: web-primary
  namespace: policy-verification-lab
  labels:
    app: web-primary
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      volumeMounts:
        - name: html
          mountPath: /usr/share/nginx/html
          readOnly: true
  volumes:
    - name: html
      configMap:
        name: primary-html
---
apiVersion: v1
kind: Pod
metadata:
  name: web-other
  namespace: policy-verification-lab
  labels:
    app: web-other
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      volumeMounts:
        - name: html
          mountPath: /usr/share/nginx/html
          readOnly: true
  volumes:
    - name: html
      configMap:
        name: other-html
---
apiVersion: v1
kind: Pod
metadata:
  name: client-allowed
  namespace: policy-verification-lab
  labels:
    access: allowed
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: client-blocked
  namespace: policy-verification-lab
  labels:
    access: blocked
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: web-primary
  namespace: policy-verification-lab
spec:
  type: ClusterIP
  selector:
    app: web-primary
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-other
  namespace: policy-verification-lab
spec:
  type: ClusterIP
  selector:
    app: web-other
  ports:
    - name: http
      port: 80
      targetPort: http
```

Both backends serve only test HTML over TCP 80, containing no credentials or public endpoints. `client-allowed`/`client-blocked` run BusyBox for `wget`, `nslookup`, and `sh`.

These Pods are **bare Pods**, without a Deployment/ReplicaSet recreating them if deleted. This model was chosen for the lab to keep names/IPs easy to control; in production, place security labels in a controller's **Pod template**.

### 7.3. Applying the manifest and waiting for Ready

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f np-lab-workloads.yaml
kubectl --context=kind-lab-k8s apply \
  -f np-lab-workloads.yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  wait --for=condition=Ready pod --all --timeout=180s
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods -o wide --show-labels
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get services
```

`--dry-run=server` checks API/admission without starting containers. If not Ready, stop and inspect Pod Events; do not use an unstarted Pod to test deny.

### 7.4. Getting current Pod IPs

Bash example:

```bash
PRIMARY_IP=$(kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pod web-primary -o jsonpath='{.status.podIP}')
OTHER_IP=$(kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pod web-other -o jsonpath='{.status.podIP}')

printf 'PRIMARY_IP=%s\nOTHER_IP=%s\n' "$PRIMARY_IP" "$OTHER_IP"
test -n "$PRIMARY_IP" && test -n "$OTHER_IP"
```

Subsequent commands use `$PRIMARY_IP` and `$OTHER_IP` from **the same Bash session**. If you switch terminals, re-export them; do not copy sample addresses from the lesson.

### 7.5. Checking EndpointSlices and existing policies

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get endpointslices -l kubernetes.io/service-name=web-primary
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get endpointslices -l kubernetes.io/service-name=web-other
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies
```

If the namespace already has non-lab policies or extended system policies causing differences, do not proceed to overlay manifests without platform team approval.

## 8. Stage 0: baseline must have all four connections succeed

### 8.1. Direct Pod IP tests to isolate DNS and Service

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"

kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"

kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"

kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"
```

Expected:

- Both commands to primary print `PRIMARY BACKEND OK`, exit code `0`.
- Both commands to other print `OTHER BACKEND OK`, exit code `0`.

If any baseline check fails, **stop**. Check Pod readiness, client image, `kubectl exec`, Pod IPs, ports, and existing policies. When baseline has not passed, later negative tests lack discriminatory value.

### 8.2. Service/DNS test as a separate control

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- nslookup web-primary
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- http://web-primary:80/
```

Commands via Service depend on DNS and load balancing. The peer policy target in this lab remains **direct Pod IP**, avoiding interference from whether Service VIPs are NATted before/after policy enforcement by the CNI.

### 8.3. Recording the baseline

```text
Context / namespace:
CNI and enforcement mode (confirmed):
client-allowed IP, labels, node:
client-blocked IP, labels, node:
web-primary IP, Ready:
web-other IP, Ready:
4 Pod-IP HTTP results:
Initial NetworkPolicies:
Observation timestamp:
```

Do not include Secrets, tokens, or business data in evidence; the lab serves only public static HTML.

## 9. Stage 1: verifying ingress allowing only client-allowed

### 9.1. Ingress policy selecting the exact backend

Save `np-ingress-allow-approved.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: primary-ingress-allow-approved
  namespace: policy-verification-lab
spec:
  podSelector:
    matchLabels:
      app: web-primary
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: allowed
      ports:
        - protocol: TCP
          port: 80
```

Meaning:

- `web-primary` becomes ingress-isolated.
- `client-allowed` gets ingress to `web-primary:80` because it is in the same namespace with `access=allowed`.
- `client-blocked` is not in the allow rule and gets no ingress to primary.
- `web-other` is not selected by this policy, so traffic into it is unrestricted by the new policy.
- Egress of both clients remains non-isolated by this policy.

### 9.2. Dry-run and apply

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f np-ingress-allow-approved.yaml
kubectl --context=kind-lab-k8s apply \
  -f np-ingress-allow-approved.yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicy primary-ingress-allow-approved -o yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods -o wide --show-labels
```

Wait for policy propagation per CNI docs and use a **new TCP connection** for each test. `apply` succeeding only confirms the API object.

### 9.3. Positive test: allowed → primary still succeeds

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"
```

Expect `PRIMARY BACKEND OK`. If it fails, the policy is not verified, even if the next negative test fails.

### 9.4. Negative test: blocked → primary must be blocked

```bash
if kubectl --context=kind-lab-k8s -n policy-verification-lab \
     exec pod/client-blocked -c client -- \
     wget -T 5 -qO- "http://$PRIMARY_IP:80/"; then
  echo "UNEXPECTED: blocked client reached primary"
else
  echo "Denial candidate: verify transport failure and controls"
fi
```

If the CNI enforces policy and no other allow rules exist, this connection is disallowed. **The `else` branch alone does not equal PASS**: `kubectl exec` can fail if the Pod is missing or the container died.

Verify the client is actually running:

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- true
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods client-blocked web-primary -o wide
```

Compare against baseline: this exact source–destination pair worked **before** the policy; currently the server still serves `client-allowed`.

### 9.5. Positive control: blocked → other still succeeds

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"
```

Expect `OTHER BACKEND OK`. If `client-blocked` also cannot reach `other`, investigate a broader client/network failure. Do not declare a policy correct based on a single failing request.

### 9.6. Ingress stage conclusion

Mark ingress verification **passed in lab** only when:

- Baseline passed for all four flows.
- `allowed → primary` succeeds after policy.
- `blocked → primary` fails at the connection layer, not merely returning HTTP 403 from the app.
- `blocked → other` still succeeds.
- Pods/labels/IPs are right, CNI enforcement is confirmed, and no other allow policy opens the flow.

## 10. Stage 2: adding egress isolation and verifying both directions

### 10.1. Egress policy for `client-allowed`

Goal: `client-allowed` may connect only over TCP 80 to `web-primary` by selector in the lab namespace. `client-blocked` remains unselected by the new egress policy.

Save `np-egress-allow-primary.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: approved-client-egress-only-primary
  namespace: policy-verification-lab
spec:
  podSelector:
    matchLabels:
      access: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: web-primary
      ports:
        - protocol: TCP
          port: 80
```

With this policy, `client-allowed` is egress-isolated; only destination `app=web-primary` TCP 80 is allowed. **DNS is not in the allow rules**, so tests using Service names may fail even though the Pod IP is allowed.

### 10.2. Safe application

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f np-egress-allow-primary.yaml
kubectl --context=kind-lab-k8s apply \
  -f np-egress-allow-primary.yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies -o wide
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicy approved-client-egress-only-primary -o yaml
```

### 10.3. Positive test: allowed → primary still succeeds

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"
```

Expect `PRIMARY BACKEND OK`. Here both **source egress** and **destination ingress** have matching allow rules.

### 10.4. Negative test: allowed → other is blocked

```bash
if kubectl --context=kind-lab-k8s -n policy-verification-lab \
     exec pod/client-allowed -c client -- \
     wget -T 5 -qO- "http://$OTHER_IP:80/"; then
  echo "UNEXPECTED: approved client reached other backend"
else
  echo "Denial candidate: verify egress rule and controls"
fi
```

The `allowed → other` pair **succeeded** at baseline and after Stage 1. If it fails only after the egress policy while positive controls keep succeeding, you have strong evidence of the policy's effect.

### 10.5. Positive control: blocked → other still succeeds

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"
```

Expect `OTHER BACKEND OK`. `client-blocked` is not selected by the new egress policy; `web-other` is not selected by the old ingress policy.

Repeat the `blocked → primary` negative test if needed to confirm the ingress policy remains intact.

### 10.6. Complete matrix

| Flow | After ingress + egress | Rule |
| --- | --- | --- |
| allowed → primary | **PASS** | Both source egress and destination ingress allow |
| blocked → primary | **DENY** | Primary ingress does not allow `access=blocked` source |
| allowed → other | **DENY** | Allowed client egress does not allow `web-other` |
| blocked → other | **PASS** | Non-isolated source egress, non-isolated destination ingress |

Once achieved, conclude **only** for the tested Pod pairs, ports, namespaces, and timestamp. Do not generalize that every flow cluster-wide is controlled.

## 11. DNS, Service VIP, and NAT can skew tests

### 11.1. Egress isolation easily blocks DNS

Before calling `http://web-primary:80`, the client normally must resolve DNS. Stage 2's egress policy allows only TCP 80 to the primary Pod, so DNS UDP/TCP 53 may be blocked.

In a real cluster, DNS may run via:

- CoreDNS/`kube-dns` Service, DNS Pods in a system namespace.
- NodeLocal DNSCache with its own address and datapath.
- Custom organization DNS/sidecar configs.

**Do not hardcode a DNS IP or Pod label without checking the cluster.** Example of an *illustrative egress snippet, suitable only if real DNS uses Pods in `kube-system` labeled `k8s-app=kube-dns`*:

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

This is **not a complete policy**. NodeLocal DNSCache or other DNS setups may require different paths/permissions. The platform team must confirm the right DNS endpoint and policy.

### 11.2. Service VIP differs from Pod IP

When calling a Service:

```text
Client Pod
  -> DNS (if using name)
  -> Service ClusterIP
  -> kube-proxy/eBPF/Service dataplane
  -> Endpoint Pod IP
  -> policy dataplane and application
```

The order of Service VIP translation, SNAT/DNAT, and enforcement can differ across CNIs. Therefore, when testing **peer selectors**, test **direct Pod IP** first, and then test Service/DNS as a separate check. If Pod IP works while ClusterIP fails, investigate Service, EndpointSlice, and dataplane; do not rush to change peer selectors.

### 11.3. Be cautious with `ipBlock` for internal traffic

Pod IPs can change when Pods are replaced. Selecting Pods by CIDR is error-prone across lifecycle, permissions, and NAT. `ipBlock` is generally better suited when controlling stable external CIDRs and the dataplane is understood.

When egress by external domain name is needed, standard Kubernetes NetworkPolicy **does not provide an FQDN selector**. You need a firewall/egress gateway or specific extended policy with an owner and dedicated tests.

### 11.4. Do not draw conclusions from node/`hostNetwork` traffic

Regular Pods, `hostNetwork` Pods, and traffic from nodes may follow different rules/datapaths; standard NetworkPolicy has node-related enforcement exceptions/limits. Testing via SSH on a node or from a privileged Pod **does not prove** enforcement between two regular Pods.

### 11.5. Old connections after a policy change

CNIs can handle connection tracking differently when rules change. Use **new** requests and TCP connections, wait a bounded propagation period, and record test timestamps. Do not assume a new policy instantaneously cuts every existing TCP connection.

## 12. False “policy blocked successfully” positives and how to avoid them

### 12.1. Typical false positives

| Symptom | Misconception | Additional evidence required |
| --- | --- | --- |
| `wget` times out from blocked client | NetworkPolicy dropped it | Baseline same flow succeeded, allowed client still reaches server, blocked client reaches other |
| `kubectl exec` errors out | Traffic was blocked | `kubectl get pod`, `exec -- true`, container status |
| HTTP 403/404 | NetworkPolicy blocked it | HTTP response came from app/proxy; test direct Pod IP transport |
| Service hostname fails to resolve | Egress to backend is blocked | Test Pod IP, check DNS egress/`resolv.conf` |
| Client connects to no destinations at all | Policy blocked the target destination | Check client/network/namespace-wide policies |
| `ping` fails | TCP/80 is definitely blocked | Test exact TCP/80; ICMP behaves differently |
| `kubectl port-forward` succeeds | NetworkPolicy allows Pod-to-Pod traffic | Run from a client Pod on the normal datapath |
| Policy object exists | CNI enforced it | Check CNI support and real traffic |
| Server logs show no requests | Packets definitely dropped | Check client attempt, endpoint, proxy, flow observability |
| Client receives HTTP 200 | Every policy is right | Need negative tests and verify real body/destination |

### 12.2. Do not swallow errors with `|| true`

Anti-pattern:

```bash
# DO NOT use to prove a deny:
kubectl exec pod/client-blocked -- wget http://POD_IP:80/ || true
```

The command can always return exit code `0` even if `kubectl exec` failed to run. In CI, separate:

1. Pod/Service Ready precondition.
2. Pre-policy positive baseline.
3. Negative test with isolated command return code and timeout.
4. Positive control run after the negative test.
5. Report **PASS**, **FAIL**, or **INCONCLUSIVE** with evidence.
6. Cleanup even when tests fail, after recording evidence and verifying the exact namespace.

### 12.3. Negative tests do not require one fixed error string

One CNI may drop silently causing a TCP timeout; another plugin may reject/reset. The `wget` tool can print different messages depending on version. Do not write tests that “only PASS if stderr equals one exact string”; base checks on failure to establish a connection, controls, and CNI verdict logs when available.

## 13. Runbook for handling unexpected matrix results

### 13.1. Ten investigation steps

1. **Right context, namespace, Pod UID/IP?** Do not use IPs from before Pod recreation.
2. **Are Pods Ready?** `kubectl get pods -o wide`, `describe pod`, image pulls, scheduling.
3. **Is the app listening on the right port?** Positive request to known Pod IP from an allowed source.
4. **Does `spec.podSelector` select the right destination/source?** Compare against live Pod labels.
5. **Does `policyTypes` cover the right direction?** Server ingress, client egress, or both.
6. **Do `from`/`to` have the right namespace/Pod selectors?** Check AND/OR and empty selectors.
7. **Does another policy allow it?** Standard NetworkPolicy is a union of rules.
8. **Does the CNI enforce NetworkPolicy?** Check version docs, agent status, and flow logs if permitted.
9. **Are DNS/Service/NAT skewing the test?** Compare Pod IP against ClusterIP and DNS name.
10. **Fix at the manifest/GitOps source**, re-run the entire baseline/positive/negative/controls suite, and monitor app errors.

### 13.2. Suitable read-only commands

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods -o wide --show-labels
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies -o yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  describe networkpolicy primary-ingress-allow-approved
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  describe pod web-primary
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get services,endpointslices
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get events --sort-by=.metadata.creationTimestamp
```

`kubectl describe networkpolicy` helps read rules, **not** as proof of datapath drops. Kubernetes Events also do not necessarily record every blocked flow; plugins may have separate flow logs/policy verdicts requiring appropriate permissions.

### 13.3. Common error table

| Unexpected result | Worthy hypothesis | Verification path |
| --- | --- | --- |
| Blocked → primary still PASSES | Wrong label/selector, another allow policy, CNI lacks enforcement | Read all policies, labels, plugin support |
| Allowed → primary is blocked | Missing ingress/egress allow, server error | Check both directions, baseline, and Pod Ready |
| Allowed → other still PASSES after egress policy | Wrong egress selector, another policy opens target, stale connections | Read other policies, open a new connection |
| Blocked → other FAILS | Client broken or extra policy despite target being a control | Read all policies, client status, and CNI |
| Pod IP OK, Service name FAILS | DNS or Service VIP route/egress | `nslookup`, Service EndpointSlice, Pod IP |
| One node behaves differently | CNI policy propagation/agent, node dataplane | Pod placement, plugin logs/metrics |
| Deny returns HTTP 403 response | Auth at app/Gateway, unlikely network deny | Inspect HTTP body/headers, direct Pod IP |
| `NetworkPolicy` exists yet has no status | Normal behavior for standard API | Traffic probes and CNI observability |
| DNS lost after default deny egress | Missing UDP/TCP 53 allow per DNS topology | Check real DNS setup, add scoped rule |
| Policy changed yet existing TCP keeps working | Conntrack and handling of established connections | Open new connection and check CNI semantics |

### 13.4. A reproducible test report template

```text
Context/namespace:
CNI / policy enforcement capability:
Apply and test timestamps:
Source Pod UID/IP/labels/node:
Destination Pod UID/IP/labels/node:
Protocol/port:
Policy names and policyTypes:
Baseline result:
Expected ALLOW/DENY:
Actual exit status / HTTP body:
Positive control:
Negative control:
Relevant other policies:
Verdict: VERIFIED / FAILED / INCONCLUSIVE
```

Choose `INCONCLUSIVE` if the baseline failed, Pods were unhealthy, or CNI enforcement could not be confirmed. Do not turn every shell failure into “deny test PASS.”

## 14. Production and CI/CD adoption

### 14.1. Map valid flows first

| Source | Destination | Port | Role |
| --- | --- | --- | --- |
| frontend | API | TCP 8080 | Business requests |
| ingress/Gateway controller | web backend | TCP 80/443 | HTTP routing |
| monitoring collector | metrics endpoint | TCP 9090 | Scrape metrics |
| app | cluster DNS | UDP/TCP 53 | Service discovery |
| app | database | TCP 5432 | Data access |
| app | identity/external service | Per real API | Auth/token/secret retrieval |

Examples only; production rollout must measure real traffic and align with application/platform owners. Applying deny egress while forgetting DNS, metrics, or external identity can break the system even while Pods stay Running.

### 14.2. Phased rollout

1. Inventory application flows via logs/metrics/architecture.
2. Identify sources and destinations with stable namespace/Pod labels.
3. Check existing policies and CNI feature support.
4. Write minimal allow rules and prepare positive/negative tests before isolating.
5. Run in staging/canary or dedicated namespaces; verify baseline.
6. Apply policies gradually and re-run the entire matrix; verify DNS/Service/health.
7. Monitor HTTP errors, timeouts, denied flows, readiness, and SLOs.
8. Roll back via GitOps/source of truth if valid traffic breaks.
9. Re-evaluate security boundaries when labels/namespaces or topologies change.

Do not apply a single cluster-wide `default-deny` policy as a “quick test.” A Kubernetes Namespace object by itself is **not** a firewall.

### 14.3. Reliable CI testing principles

A pipeline should check:

```mermaid
flowchart TD
  A["Create dedicated lab namespace"] --> B["Create four Pods and wait for Ready"]
  B --> C{"Do all four TCP 80 baselines PASS?"}
  C -->|No| X["INCONCLUSIVE or FAIL, do not certify"]
  C -->|Yes| D["Apply ingress policy and wait for propagation"]
  D --> E{"Allowed primary PASS, blocked primary DENY, blocked other PASS?"}
  E -->|No| X
  E -->|Yes| F["Apply egress policy and wait for propagation"]
  F --> G{"Allowed primary PASS, allowed other DENY, blocked other PASS?"}
  G -->|No| X
  G -->|Yes| H["Record evidence and clean up right scope"]
```

Use bounded timeouts/retries, a new connection per test, and **separate exec failures from TCP failures**. Never let a negative test pass simply because `kubectl exec` hit NotFound.

### 14.4. Label assignment permissions are part of security

If a NetworkPolicy trusts `role=trusted`, someone allowed to create Pods with that label can put themselves in the allowed group. Check:

- Who can `create/patch pods` or edit Pod templates?
- Who can label namespaces trusted by `namespaceSelector`?
- Is there admission/policy protecting sensitive labels?
- Are selectors narrow enough not to open access to unrelated Pods?
- Does the app already have independent TLS/mTLS, authentication, and authorization?

NetworkPolicy does not provide user identity and does not replace business access controls.

### 14.5. CNI extensions must be distinguished

Some CNI products have CRDs for FQDN policies, L7 HTTP, global denies, service identities, rule priorities, or flow observation. They have separate APIs/semantics and can affect flows beyond standard NetworkPolicies.

Do not assume extension features exist on every cluster; when using them, document the controller/version, owner, test criteria, and rollback path. This lesson uses **standard Kubernetes NetworkPolicy** as the foundation.

## 15. Extended scenarios requiring exact source checks

### 15.1. Cross-namespace: combining namespace and Pod labels

A backend namespace `backend` allows only frontend namespace `frontend`, Pod carrying `app=web`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: backend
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
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
```

**Illustrative** manifest, not used in the main lab. Modern Kubernetes usually has the `kubernetes.io/metadata.name` namespace label; check your cluster's labels before using. Do not think a standalone `podSelector` selects Pods in other namespaces.

**Right tests:** frontend Pod to API Pod over TCP 8080 must PASS; Pods in unauthorized namespaces to the same API Pod/port must DENY; both need controls.

### 15.2. Traffic from ingress controllers

Ingress/Gateway controllers may run in a dedicated namespace or cloud network. A backend applying ingress NetworkPolicy may block traffic from the controller, even when the Ingress/Gateway route shows Accepted/Programmed.

Identify the **real traffic source** (controller Pod, node, or LB), backend port, NetworkPolicy selectors, and CNI semantics. Do not simply open `namespaceSelector: {}` for all sources just to fix an HTTP 503/504 error.

### 15.3. Jobs, Deployments, and Pod replacement

Pod IPs can change when Deployments/ReplicaSets or Jobs create new Pods. NetworkPolicy selects **labels of live Pods** rather than locking to an old Pod IP.

For controller-managed workloads, maintain labels in `spec.template.metadata.labels` and read Pod UID/IP before each test run. For short-lived Jobs/CronJobs, use a test Pod with sufficient lifetime, record timestamps/UIDs, and do not draw conclusions from a Pod already cleaned up by TTL.

## 16. Safe lab cleanup

Before deleting, check context and resources:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods,services,configmaps,networkpolicies
kubectl --context=kind-lab-k8s get namespace policy-verification-lab
```

**Only when** `policy-verification-lab` was created solely for this lesson, contains no one else's resources/data, and you have permission to delete:

```bash
kubectl --context=kind-lab-k8s delete namespace policy-verification-lab
```

Deleting a namespace requests deletion of **all namespaced resources** inside it. For shared namespaces, do not delete the namespace; delete only the lab Pods, Services, ConfigMaps, and NetworkPolicies whose ownership you verified.

Do not remove the CNI, delete system policies, disable enforcement, or edit node firewalls during cleanup. YAML files on the learner's machine are not deleted by these commands.

## 17. Verification exercises and scenarios

### Exercise 1 — Is a negative test alone enough?

A Pod calling API `10.244.0.42:80` times out after apply, without ever testing success beforehand. List alternative causes and design a baseline + two control tests before recording “policy blocks accurately.”

### Exercise 2 — Union of policies

Policy A allows `access=allowed` to API TCP 80; policy B allows `access=blocked` to the same API TCP 80. Can you add a default-deny policy to negate B? Is the `access=blocked` flow allowed under the standard API?

### Exercise 3 — Distinguishing AND/OR

Compare a peer with `namespaceSelector: team=store` and `podSelector: role=frontend` in **the same item** against two separate peers. List the exact set of allowed Pods in each case.

### Exercise 4 — `ingress: []` vs. `ingress: - {}`

In a policy selecting all Pods with `policyTypes: [Ingress]`, how do these two structures produce opposite results? Point out the risk during YAML indentation/code review.

### Exercise 5 — Both directions isolated

Client A is egress-isolated without an allow to Server B. Server B is ingress-isolated and has an allow from A. Does the connection succeed? Why is looking only at server policy incomplete?

### Exercise 6 — DNS after deny egress

`wget http://POD_IP:80` succeeds, while `wget http://service-name:80` fails. Which DNS/NAT/EndpointSlice causes should be checked, and why shouldn't you hardcode DNS rules from another cluster?

### Exercise 7 — HTTP 403 does not prove NetworkPolicy

A disallowed client receives HTTP 403 generated by the backend. What does that tell you about the TCP connection? How should the test be adjusted to distinguish application authorization from packet drops?

### Exercise 8 — Unenforced CNI

Policy objects are right and Pod labels are right, yet `blocked` client still reaches `primary`. Give five possible causes, including CNI mode, other policies, and established connections.

### Exercise 9 — A failing positive control

After ingress policy, `blocked` client cannot reach `primary`; `allowed` client also cannot reach `primary`; `blocked` client still reaches `other`. Can you mark PASS? What must be fixed for the valid flow to recover?

### Exercise 10 — Abused security labels

A rule allows only `role=trusted`, yet any developer can create Pods carrying `role=trusted`. Propose RBAC/admission/label governance and independent application protection layers.

### Exercise 11 — CI automation

Design pseudocode comprising: creating a dedicated namespace, four-flow baseline, applying ingress/egress, testing the full matrix, confirming Pod health, reporting PASS/FAIL/INCONCLUSIVE, bounded timeouts, and cleanup even on test failure. Why does `|| true` create false positives?

### Exercise 12 — Production rollout

A namespace has API, database, DNS, metrics, ingress controller, and an external identity service. Build a required-flows table, select allow policies, define negative tests, and describe canary, SLOs, and rollback to avoid outages when applying default deny.

## 18. Key takeaways and references

- **Always run both positive and negative tests**, with a pre-policy baseline and controls from another client/target.
- **NetworkPolicy is declarative**, requiring CNI enforcement; the API server accepting YAML does not prove packets are filtered.
- **Ingress and egress isolate independently**; a connection must be allowed in every isolated direction.
- **Allow rules are additive**. A deny-all policy does not negate other allow rules in standard Kubernetes NetworkPolicy.
- **AND/OR matters:** `namespaceSelector` and `podSelector` in one peer is AND; two separate peers is OR.
- **`ingress: []` differs from `ingress: - {}`**; wrong YAML formatting can open unexpected permissions.
- **Use Pod IP to verify peer matching**, then test Service/DNS separately; CNI/NAT can affect ClusterIP results.
- **Do not rely solely on ping, port-forward, HTTP 403, or `kubectl` failure exit codes as proof**.
- **When isolating egress, design for DNS and other dependencies**, rather than hardcoding an unverified DNS topology.
- **Labels, Pod creation rights, and admission are also security boundaries**; NetworkPolicy does not replace TLS/auth and RBAC.
- **Safe application:** scope to lab namespaces, staged rollouts, telemetry, rollback from source of truth, and controlled cleanup.

### References

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
