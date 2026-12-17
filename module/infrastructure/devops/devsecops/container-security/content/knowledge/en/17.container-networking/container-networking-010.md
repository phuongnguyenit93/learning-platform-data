# Verifying Allowed Connections and Connections That Must Be Blocked

Deploying container network policies is only **the step of declaring intent**. A Kubernetes `NetworkPolicy` accepted by the API server, a Docker port switched to loopback, or a newly updated firewall rule **does not by itself prove** that dangerous connections are blocked. Direct verification on the dataplane is required: right workload, right source, right destination, right port and protocol; testing both connections that **must succeed** and connections that **must fail**.

In the **DEVSECOPS_CONTAINER_SECURITY** module, learners build container security thinking across **build → distribution → running workloads**: image design, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson in the **Container Networking** chapter answers the practical question: **How do you prove an ingress/egress policy genuinely permits required paths and rejects unauthorized paths without mistaking application, DNS, RBAC, or network errors for security outcomes?**

## Learning Objectives

After this lesson, you can:

1. Build a verification matrix of **source × destination × protocol × port × traffic direction × expected result**.
2. Distinguish configuration checks from dataplane verification, along with evidence levels `ALLOW`, `DENY`, and `INCONCLUSIVE`.
3. Design controlled **positive tests** (connections that must be allowed) and **negative tests** (connections that must be blocked) without drawing false conclusions from broken probes or dead apps.
4. Use `kubectl`, HTTP/TCP probes, Pod state, and CNI observability to verify both ingress and egress NetworkPolicies.
5. Complete a Kubernetes lab with two listening ports, three Pods, and tests isolating source, port, ingress, and egress.
6. Apply verification to DNS, Docker networks, cross-namespace traffic, external egress, NAT, IPv6, and exceptions such as `hostNetwork`.
7. Integrate verification into CI/GitOps, collect evidence, detect drift, and troubleshoot unexpected test results.

## 1. From Security Intent to Evidence

Consider an API service that should accept TCP/8080 only from the frontend, and initiate outbound connections only to an approved database and DNS. A pipeline checking YAML can confirm a `NetworkPolicy` exists. Yet if the CNI lacks enforcement, another `allow-all` policy exists, Pod labels changed, or traffic takes an alternate `hostNetwork` path, **live connections** can still violate design.

```mermaid
flowchart LR
    A["Design allowed flows"] --> B["Manifests, NetworkPolicy, firewall"]
    B --> C["Deploy and verify config"]
    C --> D["Positive probe: must connect"]
    D --> E["Negative probe: must be blocked"]
    E --> F["Observe CNI / gateway / app"]
    F --> G{"Evidence sufficient and consistent?"}
    G -- "Yes" --> H["PASS + store evidence"]
    G -- "No" --> I["FAIL or INCONCLUSIVE; investigate"]
```

### Three Conclusion Categories to Distinguish

| Conclusion | Criteria | Must Not Be Confused With |
| --- | --- | --- |
| **PASS — ALLOW** | Probe from right source to right destination/port succeeds at protocol level; app responds as expected | `kubectl exec` succeeds while the request inside fails |
| **PASS — DENY** | From a prohibited source, a **new** connection fails to establish; both target/probe and control source work; ideally flow logs show policy drop/reject | An isolated timeout from a dead server, broken DNS, image missing `wget`, RBAC denying `exec`, or broken routing |
| **INCONCLUSIVE** | Probe, DNS, Pod, CNI, or permissions unverified; cannot isolate policy block from other faults | Labeling `PASS — DENY` merely because a command exited non-zero |

For HTTP, status `401` or `403` generally proves the request **reached the application/gateway layer** and was rejected at L7; it is **not** evidence NetworkPolicy blocked the TCP connection. Conversely, a successful TCP handshake does not prove the app permits data access; L3/L4 and L7 checks must be kept separate.

**Rule:** A credible negative test requires **control tests** confirming the target port is listening, the test source works, and an equivalent allowed path completes. CNI flow visibility or host/gateway filter logs strengthen confidence in a "blocked by policy" claim.

## 2. Build the Connectivity Matrix Before Running Commands

Every row in the matrix must answer all six questions: **Who calls? Calling where? Over which protocol? Which port? What is expected? Where is it observed?** Record at minimum:

| Field | Example | Reason |
| --- | --- | --- |
| Source identity | Pod label `app=frontend` in namespace `web`; ServiceAccount; node | NetworkPolicy selects Pods/namespaces, while ServiceAccounts and nodes require checking in other policies |
| Destination identity | Pod `app=api` in `backend`; external IP/CIDR | Confirms actual target; avoids confusing Service VIP with Pod IP |
| Protocol/port | TCP/8080, TCP/5432, UDP/TCP 53 | L4 allowlist; tests exact listening port |
| Direction | Ingress to backend and/or egress from source | When both sides are isolated, **both sides** must allow |
| Expected | ALLOW/DENY | Both negative and positive tests must be planned clearly |
| Evidence | Exit code, HTTP status, timestamps, CNI verdict, policy hash | Proves results and aids regression debugging |

Example matrix for a system:

| Source | Destination | Flow | Expected | Control Risk |
| --- | --- | --- | --- | --- |
| `frontend` | `api` TCP/8080 | Internal Pod → Pod | ALLOW | Keeps app working properly |
| `untrusted` | `api` TCP/8080 | Internal Pod → Pod | DENY | Unauthorized lateral movement |
| `frontend` | `api` TCP/9090 | Simulated admin port | DENY | Blocks unexposed ports |
| `api` | `database` TCP/5432 | Egress → DB | ALLOW | Maintains required dependency |
| `untrusted` | `database` TCP/5432 | Egress/ingress | DENY | Prevents unauthorized DB access |
| `api` | Cluster DNS UDP/TCP 53 | Egress → resolver | ALLOW | Preserves name resolution |
| `api` | Unapproved external endpoint TCP/443 | Egress → Internet | DENY | Limits exfiltration |
| Internet | Node admin port | External → host | DENY | Prevents exposing management services |

**A DENY row only holds value if the target path exists.** For example, testing `frontend → api:9090` should use a server genuinely listening on port 9090; otherwise failure may simply mean "port closed", proving nothing about NetworkPolicy.

## 3. Understand Which Network Layer Is Being Tested

### 3.1 Kubernetes Flow Model

```mermaid
flowchart LR
    C["Client Pod"] --> S["Service VIP"]
    S --> T["Target Pod"]
    C -. "Egress policy" .-> E["CNI enforces"]
    E -. "Ingress policy" .-> T
    G["Ingress/Gateway/LB"] --> S
    T --> D["DNS / database / Internet"]
```

Kubernetes `Service` routes to Pods—it **is not a caller allowlist**. Standard `NetworkPolicy` governs **L3/L4** ingress/egress to/from selected Pods when enforced by the CNI. Policies are **additive unions of allow rules**: there is no deny priority order in the standard API. If another policy allows all traffic to the same Pod, adding a default-deny policy **cannot** revoke that permission.

Traffic addresses may be translated by Service DNAT, SNAT, egress gateways, or LoadBalancers; whether policies apply pre- or post-NAT depends on CNI and topology. When verifying, test both **the real user path** (Service/Gateway) and **direct Pod IPs** when isolating root causes.

### 3.2 Evidence Types Do Not Substitute for One Another

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `kubectl apply --dry-run=server` | API/admission accepts manifest | That the CNI drops packets |
| `kubectl get/describe networkpolicy` | Rules/selectors are stored | That live traffic follows rules |
| `kubectl get pods -o wide` | Pod, IP, node, current status | That the app is listening or paths are allowed |
| `kubectl exec pod -- true` | API/`exec` into Pod works | That the Pod's network traffic is allowed |
| HTTP/TCP/UDP probe | Observes traffic and app layer at test time | By itself cannot reliably distinguish policy deny from network fault |
| CNI flow log/verdict | CNI reports ALLOW/DROP/REJECT with source/dest/port | That L7 auth is right; or that gateway/host policies were checked |
| Gateway/firewall log | External cluster ingress/egress at observation point | Pod↔Pod traffic not traversing that gateway |

No single tool speaks for every layer. Sound evidence pairs **manifests, object snapshots, and dataplane probes**; for negative tests, include **policy verdicts** if supported by your CNI.

### 3.3 NetworkPolicy Works Only When Supported by the Plugin

The Kubernetes API can accept NetworkPolicies even when the CNI does not enforce them. Before starting the lab, confirm your test cluster's CNI and ingress/egress enforcement support. Flow observability varies by CNI (such as Hubble for Cilium, Flow Logs for Calico, or egress gateway logs). Never copy a command for one CNI assuming it works identically on another.

Special traffic paths (Pod ↔ node, host-network Pods, control plane, loopback, node-local DNS) follow CNI-specific exceptions or behaviors; **never cite a single Pod↔Pod test to declare the entire node or Internet protected**.

## 4. Designing Positive and Negative Tests Without False Results

### 4.1 Positive Tests Need Deterministic Responses

To confirm HTTP `ALLOW`, choose a stable endpoint requiring no real secrets and returning an expected status code (such as `200`). If an app returns `404`, `503`, or only a TCP handshake, conclusions must reflect the exact layer tested. Raw TCP can use a handshake probe; HTTP requires verifying HTTP status; DNS requires checking the resolver and expected records.

### 4.2 Controlled Negative Tests

A probe timing out can result from:

1. Target Pod not Ready, server not listening.
2. Wrong IP/port, or Pod rescheduled with a new IP.
3. `kubectl exec` rejected by RBAC/API server, or client lacking `wget`/`curl`/`nc`.
4. DNS failure; connection never even reached the intended target.
5. Broken CNI, lost route, unexpected node/firewall block.
6. NetworkPolicy or host firewall **genuinely blocking it**.

Therefore, the minimum verification sequence is **server self-health → probe tool health → baseline allowed connection → apply deny → denied connection → CNI observation → restore allow → allowed connection**.

### 4.3 Test New Connections, Not Existing Open Connections

Some implementations use connection tracking; established connections may not tear down immediately when policies change. Each test should initiate a **fresh TCP connection** in a new probe process rather than reusing HTTP keep-alive. Wait for policy convergence if the cluster has propagation delay, bound retry counts, and record timestamps. Never use infinite retries that mask failure signals.

### 4.4 Results Matrix Including "Inconclusive"

| Observation | Valid Conclusion |
| --- | --- |
| Positive HTTP 200 when allowed | `PASS — ALLOW` at test time |
| Negative fails and CNI reports policy deny, control still works | `PASS — DENY` with strong evidence |
| Negative times out, control HTTP 200, no flow verdict available | `OBSERVED DENIAL` consistent with policy; add flow evidence before claiming definite cause |
| Negative returns HTTP 403 | Traffic reached the HTTP layer; **FAIL** if goal was L3/L4 blocking |
| Negative hits `kubectl exec` Forbidden | `INCONCLUSIVE` for NetworkPolicy |
| Positive 200 hits wrong Pod or different Service | `FAIL` from measuring wrong flow; fix target selection |
| Negative times out, positive also times out | `INCONCLUSIVE` or app/network readiness issue; never mark PASS |

## 5. Lab Preparation — 3-Pod Model with 2 Listening Ports

This lab focuses on **verification**, not attack testing. Use a dedicated namespace `net-verify-lab` with three Pods:

- `server`: serves HTTP on **both ports 8080 and 9090**, proving port 9090 is blocked by policy rather than lacking a listener.
- `allowed`: source expected to be permitted to server TCP/8080.
- `blocked`: source expected to be rejected to server TCP/8080, even while granted egress to the target so server-side ingress is isolated cleanly.

**Prerequisites:** Linux/macOS/WSL shell with Bash and `kubectl`; a **sandbox** cluster with rights to create namespaces/Pods/NetworkPolicies; enforcing CNI. Connectivity to pull `python:3.13-alpine` and `busybox:1.36.1` from a registry or trusted internal mirror. No Secrets, no NodePort/LoadBalancer, and no Internet traffic.

> **Scope:** Examples suit test environments only. In production, pin verified image digests, use controlled accounts/namespaces, and deploy policies with review and rollout/rollback plans. Never run traffic-breaking steps in user-serving namespaces.

### Step 1 — Create Test Namespace

```bash
kubectl create namespace net-verify-lab
kubectl get namespace net-verify-lab
```

If the namespace already exists, verify it is your lab and **never delete or overwrite** another team's resources. To keep commands concise, set:

```bash
NS=net-verify-lab
```

### Step 2 — Create Three Pods

Save `pods.yaml` in **your own local lab directory** (not inside the lesson repository):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: server
  labels:
    role: server
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.13-alpine
      command:
        - sh
        - -c
        - |
          python -m http.server 8080 --bind 0.0.0.0 --directory /tmp &
          exec python -m http.server 9090 --bind 0.0.0.0 --directory /tmp
      ports:
        - containerPort: 8080
        - containerPort: 9090
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: allowed
  labels:
    role: allowed
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: blocked
  labels:
    role: blocked
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Apply and capture details:

```bash
set -euo pipefail
kubectl apply -n "$NS" -f pods.yaml
kubectl wait -n "$NS" \
  --for=condition=Ready \
  pod/server pod/allowed pod/blocked --timeout=180s
kubectl get pods -n "$NS" -o wide --show-labels
SERVER_IP="$(kubectl get pod server -n "$NS" -o jsonpath='{.status.podIP}')"
test -n "$SERVER_IP"
printf 'Server Pod IP: %s\n' "$SERVER_IP"
```

In this lab we use **Pod IP** directly without a Service or DNS. This eliminates DNS/Service routing effects to test Pod ↔ Pod connectivity directly. Pods can be rescheduled and receive new IPs; whenever a Pod restarts, **re-resolve** `SERVER_IP` before testing.

### Step 3 — Verify Probe Tools and Both Listeners

The following commands confirm the HTTP server returns 200 **on both ports** inside the Pod:

```bash
kubectl exec -n "$NS" server -- python -c \
  'import urllib.request
for port in (8080, 9090):
    response = urllib.request.urlopen(
        f"http://127.0.0.1:{port}/", timeout=3
    )
    assert response.status == 200, (port, response.status)
print("PASS: both listeners healthy")'

kubectl exec -n "$NS" allowed -- sh -c 'command -v wget >/dev/null'
kubectl exec -n "$NS" blocked -- sh -c 'command -v wget >/dev/null'
```

If this step fails, **halt the lab** and inspect Pod logs/readiness/images rather than proceeding to mark `DENY`. The Python HTTP server serves only a test directory with no sensitive data.

### Step 4 — Probe Functions That Distinguish Failures

In the same Bash shell, define:

```bash
probe_http() {
  local source="$1"
  local port="$2"
  kubectl exec -n "$NS" "$source" -- \
    wget -q -T 3 -O /dev/null "http://$SERVER_IP:$port/"
}

expect_allow() {
  local source="$1" port="$2"
  kubectl exec -n "$NS" "$source" -- true
  if probe_http "$source" "$port"; then
    printf 'PASS ALLOW: %s -> %s:%s\n' "$source" "$SERVER_IP" "$port"
  else
    printf 'FAIL ALLOW: %s -> %s:%s\n' "$source" "$SERVER_IP" "$port" >&2
    return 1
  fi
}

expect_block_observed() {
  local source="$1" port="$2"
  # Control: API/exec and probe tool still work.
  kubectl exec -n "$NS" "$source" -- true
  kubectl exec -n "$NS" "$source" -- sh -c 'command -v wget >/dev/null'
  if probe_http "$source" "$port" >/dev/null 2>&1; then
    printf 'FAIL DENY: %s reached %s:%s\n' "$source" "$SERVER_IP" "$port" >&2
    return 1
  else
    printf 'OBSERVED DENIAL: %s -> %s:%s\n' "$source" "$SERVER_IP" "$port"
  fi
}
```

The second function records **OBSERVED DENIAL** without automatically claiming "blocked by CNI". Upgrading to a grounded `PASS — DENY` requires confirming controls still succeed and, where feasible, **reading flow verdicts from the CNI**. `expect_allow` intentionally does not treat `kubectl exec -- true`'s exit code as a network outcome; the `wget` request itself must succeed.

## 6. Verification Lab — Baseline, Deny, Allow, and Separating Both Directions

### Step 5 — Baseline Without NetworkPolicies

Verify all pairs work when **no other policies** restrict them in the namespace:

```bash
expect_allow allowed 8080
expect_allow allowed 9090
expect_allow blocked 8080
```

If any probe fails, negative results in later steps cannot serve as evidence. Inspect the network plugin, container readiness, routing, node firewalls, and cluster default policies.

### Step 6 — Apply Default-Deny for Both Ingress and Egress

Save `default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

```bash
kubectl apply -n "$NS" -f default-deny.yaml
kubectl get networkpolicies -n "$NS"

# Confirm server remains healthy over localhost inside the Pod.
kubectl exec -n "$NS" server -- python -c \
  'import urllib.request; assert urllib.request.urlopen("http://127.0.0.1:8080/", timeout=3).status == 200'

expect_block_observed allowed 8080
expect_block_observed blocked 8080
```

**Expected:** both sources fail to reach the server by Pod IP; DNS is uninvolved. If they still connect, the CNI may not enforce policies, another allow policy exists in the namespace, or labels/network paths differ. Wait within reasonable limits for CNI convergence, inspect policies selecting the Pods and observe flows—**never add `allow-all` as a temporary fix**.

### Step 7 — Open Egress Only from Both Sources; Keep Server Ingress Blocked

Goal: prove **permitting egress cannot bypass isolated ingress**. Save `probes-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-probes-egress
spec:
  podSelector:
    matchExpressions:
      - key: role
        operator: In
        values: ["allowed", "blocked"]
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              role: server
      ports:
        - protocol: TCP
          port: 8080
        - protocol: TCP
          port: 9090
```

```bash
kubectl apply -n "$NS" -f probes-egress.yaml
expect_block_observed allowed 8080
expect_block_observed blocked 8080
```

At this stage, egress from both probes to `server` on TCP/8080 and TCP/9090 is **permitted by egress policy**; `server` still has no ingress allow. Failure here (paired with matching flow verdicts) proves **destination ingress control** enforces independently.

### Step 8 — Open Ingress Only from `allowed` to TCP/8080

Save `allow-server-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-server-ingress
spec:
  podSelector:
    matchLabels:
      role: server
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: allowed
      ports:
        - protocol: TCP
          port: 8080
```

Verify both **source** and **port**, rather than testing only one positive path:

```bash
kubectl apply -n "$NS" -f allow-server-ingress.yaml
expect_allow allowed 8080
expect_block_observed blocked 8080
expect_block_observed allowed 9090
```

**Why all three results matter:**

- `allowed → server:8080` succeeds: both source egress and destination ingress permit it.
- `blocked → server:8080` fails: source still has egress to 8080, yet is **absent from destination ingress selectors**.
- `allowed → server:9090` fails: 9090 **has a live listener** (verified in Steps 3/5) and source has egress to 9090, yet ingress opens only TCP/8080.

A negative result can still stem from another CNI/network fault; correlate positive paths and CNI flow logs to confirm policy impact.

### Step 9 — Remove Egress Allow, Keep Ingress Allow: Prove Source Role

```bash
# Strictly within your lab namespace.
kubectl delete networkpolicy allow-probes-egress -n "$NS"

# Server still allows ingress from allowed:8080, yet source lost egress allow.
expect_block_observed allowed 8080

# Restore the reviewed policy; the allowed path must work again.
kubectl apply -n "$NS" -f probes-egress.yaml
expect_allow allowed 8080
```

This isolates the **source egress** variable while leaving server ingress intact. After restoring, if `expect_allow` fails, **the lab cannot be marked PASS**; re-check NetworkPolicy objects, CNI rule propagation, server health, and namespace labels.

### Step 10 — Lab Results Recording Table

| Phase | Source → Destination | Expected | Explanation If Accurate |
| --- | --- | --- | --- |
| Baseline | `allowed → server:8080` | ALLOW | Confirms probe and listener |
| Baseline | `allowed → server:9090` | ALLOW | Confirms negative-test port is truly open |
| Baseline | `blocked → server:8080` | ALLOW | Confirms `blocked` source has initial connectivity |
| Default-deny | `allowed → server:8080` | DENY | No allow in either direction |
| Egress-only | `allowed → server:8080` | DENY | Server ingress still blocks |
| Egress + ingress | `allowed → server:8080` | ALLOW | Both sides allow |
| Egress + ingress | `blocked → server:8080` | DENY | Ingress source selector takes effect |
| Egress + ingress | `allowed → server:9090` | DENY | Rule restricts TCP destination port |
| Remove egress | `allowed → server:8080` | DENY | Source egress takes effect |
| Restore egress | `allowed → server:8080` | ALLOW | Business flow unbroken |

Record timestamps, cluster/namespace names, CNI version, image digests, labels, policy list, and probe results. If the CNI provides flow logs, save corresponding verdicts in an appropriately access-controlled location without putting sensitive data in public artifacts.

### Step 11 — Clean Up Exact Lab Resources

```bash
# Delete only if the namespace belongs to the lab and holds no other workloads.
kubectl delete namespace net-verify-lab
```

Never delete shared namespaces for lab cleanup. The guided YAML files belong in your own working directory rather than modifying other course files.

## 7. Verifying Cross-Namespace Network Policies

The lab above used same-namespace `podSelector`. Real systems typically require `ingress-system → payments`, `frontend → backend`, or `monitoring → exporter` across namespaces. In those cases, test both **authorized namespaces** and **unauthorized namespaces carrying the same Pod labels**.

Example policy **in namespace `backend`** allowing only Pod `app=gateway` from a namespace labeled `team=edge` to TCP/8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-ingress-from-edge-gateway
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              team: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

Because both selectors sit in **the same `from` item**, the condition is **AND**. Splitting into two items makes it **OR**, potentially opening access to every Pod in namespace `team=edge` **or** every Pod `app=gateway` in `backend`—utterly different from intent.

Test matrix:

| Source Pod | Source Namespace | Pod Label | Expected to `backend:8080` |
| --- | --- | --- | --- |
| `gateway-prod` | `edge` with `team=edge` | `app=gateway` | ALLOW |
| `unrelated` | `edge` with `team=edge` | `app=other` | DENY |
| `fake-gateway` | `sandbox` with `team=sandbox` | `app=gateway` | DENY |

In real testing, give both negative sources **verified egress to the target** so failures are not caused by source egress policy. Then inspect backend ingress verdicts. Pod/namespace labels must be **governed via RBAC/admission**: if untrusted actors can apply `team=edge`, label-based policies fail to provide the intended trust boundary.

## 8. Verifying DNS, TCP/UDP, FQDN, and External Egress

### 8.1 Separate DNS Verification from Connection Verification

When a Pod cannot call `https://api.partner.example`, at least four layers can fail: DNS resolution, routing/TCP, TLS, and HTTP auth. Never mark `DENY` on NetworkPolicy merely because the app reports "could not resolve host".

Separate sequence:

1. Check the Pod's actual DNS resolver (DNS Service/NodeLocal DNSCache/proxy); inspect `/etc/resolv.conf` if authorized.
2. Test querying an organization-controlled test domain, recording resolver and response.
3. Test TCP to the authorized test endpoint's **IP/port**.
4. Verify TLS hostname/certificate, HTTP status, and application-layer API permissions.

Illustrative commands (requiring corresponding tools in the Pod):

```bash
# Run exclusively in test namespaces against organization-controlled endpoints.
kubectl exec -n "$NS" allowed -- cat /etc/resolv.conf
kubectl exec -n "$NS" allowed -- nslookup kubernetes.default.svc.cluster.local
```

With default-deny egress, DNS can remain blocked until adding UDP **and** TCP port 53 to the real resolver. If the cluster uses NodeLocal DNSCache or host-network DNS, a policy targeting only CoreDNS Pods in `kube-system` may **fail to match the DNS path**; verify per CNI and topology. A successful `nslookup` does not prove the app is allowed to connect to the returned IP.

### 8.2 UDP Is Not Tested Like TCP

UDP has no TCP handshake. Sending a UDP packet successfully **does not prove the target received it**, and a timeout can stem from an unresponsive app. When testing UDP:

- Use a test service with a deterministic response (such as controlled DNS or a lab UDP echo server).
- Verify both request and response, UDP port and protocol, and CNI flow verdicts if available.
- Never run TCP `nc -z` and declare a UDP policy verified.

### 8.3 Standard NetworkPolicy Does Not Control FQDNs Directly

Standard Kubernetes `NetworkPolicy` supports Pod/namespace selectors, `ipBlock`, ports, and protocols; **it has no native allowlist by hostname, URL path, or certificate identity**. If egress to `api.partner.example` is required, consider:

- An egress proxy/gateway enforcing hostname/HTTP destination and TLS, with auditing and auth.
- CNI FQDN-aware policies if supported by your platform, after verifying DNS observation, TTL, caching, and IPv6 behavior.
- Organization-managed IPs/CIDRs when endpoints are static, accounting for IP changes and cloud NAT.

Do not treat `TCP 443 → 0.0.0.0/0` as a valid egress allowlist; it permits countless unrelated destinations. For IPv6, test `::/0` and IPv6 CIDRs on dual-stack clusters; IPv4-only policies can leave IPv6 paths wide open.

### 8.4 Safe Test Targets and Metadata Endpoints

When testing that external egress is blocked, target an **organization/lab-controlled canary endpoint**, never send probes to third-party assets. For metadata endpoints or node APIs, prioritize auditing policies/firewalls, flow logging, and cloud-supported metadata hardening; never attempt to extract real credentials or sensitive data.

Pod ↔ node, host-network workloads, Service SNAT/DNAT, NAT gateways, and egress proxies can be handled differently by the CNI than Pod ↔ Pod traffic. A lab test to a Pod IP **does not substitute** for verifying Internet, node, and LoadBalancer paths.

## 9. Docker and Host Ports: Verifying from Outside In

Docker ingress verification must distinguish **in-container services**, **published host ports**, and **external-host firewalls**.

Example exposing HTTP strictly on Docker host loopback:

```bash
# On a lab host, with unused port 18080:
docker run -d --rm --name verify-loopback \
  -p 127.0.0.1:18080:80 nginx:stable-alpine

docker port verify-loopback
docker inspect --format '{{json .NetworkSettings.Ports}}' verify-loopback
curl --fail --max-time 3 http://127.0.0.1:18080/ -o /dev/null
```

Three matching checks:

| Probe | Test Source | Expected |
| --- | --- | --- |
| Internal container to port 80 | Container on eligible network | ALLOW |
| `curl` to `127.0.0.1:18080` on Docker host | Host itself | ALLOW |
| Second machine on lab network to Docker host LAN IP port 18080 | Authorized second machine | DENY per configured bind and firewall |

Test command from the **second machine** (authorized test network only):

```bash
# Replace <DOCKER_HOST_LAN_IP> with the lab host's actual LAN IP.
# Never use public IPs or scan IP ranges.
curl --connect-timeout 3 --max-time 5 \
  "http://<DOCKER_HOST_LAN_IP>:18080/"
```

The external command is expected **not** to connect; strong conclusions require confirming the host has live routes and active firewalls while the localhost probe still passes. Docker Desktop on Windows/macOS forwards ports via a VM; older Docker Engine releases had exceptions allowing L2 peers to reach loopback-published ports in certain configs. **Always verify from an actual external network** and maintain host/cloud firewalls as an independent defense layer.

```bash
docker rm -f verify-loopback
```

If a container uses `--network host`, `-p` port publishing generally loses meaning; inspect live host listeners directly and restrict privileges. Standard Kubernetes NetworkPolicy likewise has CNI-dependent limits for `hostNetwork` Pods.

## 10. Automating Verification Suites in CI/GitOps

To avoid relying on manual checks, define **test cases with explicit expectations**, executed after workloads and NetworkPolicies converge in a staging cluster. Example test data structure:

```yaml
tests:
  - id: frontend-to-api
    source: {namespace: web, podLabel: "app=frontend"}
    target: {namespace: backend, service: api, port: 8080, protocol: TCP}
    expect: allow
    response: "http:200"
  - id: sandbox-to-api
    source: {namespace: sandbox, podLabel: "app=probe"}
    target: {namespace: backend, service: api, port: 8080, protocol: TCP}
    expect: deny
    requireControl: true
  - id: api-to-unapproved-egress
    source: {namespace: backend, podLabel: "app=api"}
    target: {ip: "<owned-canary-ip>", port: 443, protocol: TCP}
    expect: deny
    requireControl: true
```

This is an **illustrative schema** for a custom test harness, not a native input file for `kubectl` or an out-of-the-box tool. A real CI harness selects Pods by label, resolves Service/Pod IPs, spawns fresh probes, and records evidence.

### Recommended CI Gate

```mermaid
flowchart TD
    A["PR modifies network policy / workload"] --> B["Validate YAML, selectors, policyTypes"]
    B --> C["Review newly allowed paths"]
    C --> D["Deploy to staging namespace/cluster"]
    D --> E["Wait for workload Ready and CNI convergence"]
    E --> F["Run ALLOW controls"]
    F --> G{"Controls pass?"}
    G -- "No" --> X["INCONCLUSIVE / FAIL: halt release"]
    G -- "Yes" --> H["Run DENY probes"]
    H --> I{"Zero forbidden paths open?"}
    I -- "No" --> X
    I -- "Yes" --> J["Review CNI verdicts / flow logs"]
    J --> K{"Evidence sufficient?"}
    K -- "No" --> X
    K -- "Yes" --> L["Save report, request approval"]
```

**Execution rules:**

- A failed positive test is **FAIL**; a negative test that connects is also **FAIL**.
- Broken probes, missing permissions, unsupported CNIs, or undetermined causes are **INCONCLUSIVE** and **must not pass the gate**.
- Run tests in isolated namespaces; grant jobs minimal permissions to `get`/`list`/`exec` target Pods, read NetworkPolicies, and observe required flows.
- Never create wildcard `allow all` network policies in production to run tests.
- Archive records with commit/GitOps revision, image digest, namespace, Pod labels, policy version, CNI version, timestamp, source/dest/port, exit code, HTTP status, and verdict. Redact sensitive info; never upload kubeconfigs/ServiceAccount tokens.
- Re-run tests after CNI changes, Kubernetes upgrades, ingress controller, DNS architecture, firewall, service mesh, egress gateway, or network topology updates.

### Layered Negative Verification

For any `DENY` testcase, measure at least:

1. **Server control:** endpoint is listening and answers properly from an allowed source.
2. **Probe control:** tool is present and `kubectl exec` works.
3. **Prohibited path:** initiate a fresh connection from the disallowed source to the exact IP/port.
4. **Cross-check:** CNI logs a matching DROP/REJECT verdict, or gateway/firewall records a block; if logs are unavailable, state the exact evidence level.
5. **Recovery:** after deliberate policy edits, re-test an `ALLOW` path to ensure legitimate flows were not broken.

Note carefully: timeouts can stem from **infrastructure failure**, not **proper security**. Never use "command exited nonzero" as sole proof of system trustworthiness.

## 11. Troubleshooting When Results Contradict the Matrix

### Case A — A Connection That Should Be Blocked Still Succeeds

1. Verify you did not target the wrong Pod/port/namespace: check `kubectl get pods -o wide --show-labels`.
2. Read **all** NetworkPolicies selecting the Pod for ingress/egress. Standard NetworkPolicy unions allow rules; another `allow-all` policy may open the path.
3. Check whether `podSelector` and `namespaceSelector` express AND/OR as intended; verify who can modify Pod/namespace labels.
4. Inspect CNI support/enforcement, Pod `hostNetwork`, Service/NAT paths, IPv6, node-bound traffic, and network plugin exceptions.
5. Cross-check CNI flow logs/verdicts; confirm the connection was fresh, not an older conntrack session.
6. Narrow excess rules or fix policies via review, then retest both positive and negative cases so business flows remain intact.

### Case B — A Connection That Should Be Allowed Is Blocked

1. Check application health, listening port, protocol, Pod Ready state, and endpoints; avoid editing policies when the app itself is broken.
2. Check both source egress and destination ingress, including default-deny on both sides.
3. When calling by hostname, verify DNS, NodeLocal DNSCache, and UDP/TCP 53, then test by IP.
4. Check `Service`, `targetPort`, selectors/endpoints, NAT/SNAT, and gateway network policies if traffic routes via a controller.
5. Inspect flow logs and exact error details (DNS failure, TCP timeout, connection refused, HTTP 401/403/5xx) without conflating layers.
6. Add the **narrowest** needed rule, re-run the ALLOW/DENY matrix, and audit the change.

### Case C — Results Are Inconsistent Over Time

Check CNI policy propagation delays, Pod rescheduling changing IPs, Service endpoint churn, DNS TTL/caching, external IP rotation, node differences, MTU, source NAT, conntrack sessions, or asymmetric network paths. Test across multiple nodes/replicas with bounded retries; mark `INCONCLUSIVE` until the root cause is identified.

## 12. Responding When Egress Leakage Is Detected

Suppose the matrix specifies Pod `api` may connect only to the database and egress gateway, yet flow logs reveal direct connections to an unknown IP:

1. **Record:** Pod UID, namespace, image digest, node, ServiceAccount, timestamp, destination IP/port, policy snapshot, and CNI/gateway verdicts; keep sensitive payloads out of logs/tickets.
2. **Scope:** check whether the IP belongs to an allowlist or post-NAT gateway/proxy; separate health checks, DNS, and telemetry from anomalous traffic.
3. **Restrict connectivity:** apply policy/CNI/firewall containment per runbook while evaluating impact on `ALLOW` flows; never blindly delete all policies during an incident.
4. **Protect secrets:** if credential exposure is plausible, coordinate token revocation/rotation, assess follow-on access, and audit ServiceAccount/RBAC.
5. **Find root cause:** identify exploited app/dependency vulnerabilities, images, runtime configs, or abused privileges; correlate network logs, runtime alerts, and build provenance as needed.
6. **Recover:** deploy verified images, tighten allowlists, re-run the positive/negative matrix, and monitor for recurrence.
7. **Post-incident:** update test cases, drift alerts, and exception approval workflows with owners/expirations.

Network checks do not prove data was not exfiltrated prior to test time. They provide **point-in-time behavioral evidence** and must pair with continuous monitoring and incident investigation.

## 13. Common Mistakes During Verification

| Mistake | Why the Conclusion Is Wrong | How to Fix |
| --- | --- | --- |
| Running `kubectl apply` and marking "blocked" | API acceptance proves nothing about dataplane enforcement | Probe live traffic and inspect CNI enforcement |
| Testing only a port with no listener | Failure may mean service down, not policy enforcement | Open two listening ports in lab and baseline both |
| Running only negative tests without positive controls | A dead server makes negative tests "succeed" | Verify health and allowed paths before/after |
| Failing `wget` due to missing binary | Non-zero exit mistaken for policy deny | Verify command/tool and `kubectl exec` health |
| Using HTTP 403 as proof of network deny | HTTP responses occur only after L7 receives the request | Distinguish L4 blocking from app/gateway auth |
| Testing ingress only while ignoring egress | Compromised Pods can still connect outbound | Bidirectional matrix and dedicated egress tests |
| Reading policies as an ordered rule list | Standard NetworkPolicy unions allow rules | Inspect every policy selecting the Pod |
| Confusing OR/AND in selectors | Unintentionally widens allowed sources | Check YAML indentation; test negative namespaces |
| Testing IPv4 only | Dual-stack clusters may pass traffic over IPv6 | Add IPv6 tests and matching CIDR policies |
| Assuming ClusterIP/Ingress authenticates callers | Routing does not replace authorization | Verify network policy **and** app auth/TLS |
| Testing Pod IP and declaring external LB safe | Ignores NodePorts, NAT, cloud firewalls, ingress controllers | Test each actual access path |
| Using a `hostNetwork` Pod as a normal probe | Host networking has different policy behavior than Pod networks | Pick a Pod-network probe; test host paths separately |
| Testing only once right after deploy | Policy, label, CNI, or topology drift can reopen paths | Automate, audit, and retest periodically |

## 14. Pre-Release Verification Checklist

- [ ] Matrix of **ALLOW and DENY** connections by source/destination/protocol/port/direction approved by service owners.
- [ ] Exact Pod, namespace, labels, image digest, and CNI version recorded for the test.
- [ ] Confirmed target app actually listens and responds on **ports used for negative tests**.
- [ ] At least one active positive control exists for every endpoint type.
- [ ] Probe tools and `kubectl exec`/API/ServiceAccount permissions verified working; never mistake RBAC errors for deny signals.
- [ ] Policies applied in the test namespace; CNI enforces both `Ingress` and `Egress`.
- [ ] Verified **both sides** for Pod↔Pod connections: source egress and destination ingress.
- [ ] For blocked connections, tested **wrong source** to right port and **right source** to wrong port with an active listener.
- [ ] For allowed paths, recorded exact HTTP/TCP/UDP outcomes rather than ping or `exec true`.
- [ ] Correlated verdicts in CNI/host/gateway where available; unexplained timeouts marked `INCONCLUSIVE`.
- [ ] Verified DNS, Service VIP, SNAT/DNAT, node/host-network, egress proxies, and IPv6 where in scope.
- [ ] Sent no probes to unowned endpoints; never disrupted production to run tests.
- [ ] Archived timestamps, policy snapshots, positive/negative results, versions, and exception justifications securely.
- [ ] CI/GitOps rejects releases if positive tests fail, negative tests connect, or tests are inconclusive.
- [ ] Plans ready for rollback, incident handling, image rescanning, and re-verification after CNI/topology changes.

## 15. Self-Check Questions

1. Why does `kubectl get networkpolicy` showing a policy exist not guarantee traffic is blocked?
2. Why does a negative test need a genuinely listening port? If the port is closed, what conclusion is valid?
3. Why cannot HTTP `403` be cited as proof that NetworkPolicy blocked traffic at L4?
4. In the lab, why must `allowed → server` still fail in the "egress-only" step?
5. Why must `blocked → server:8080` fail even after `blocked`'s egress is allowed?
6. Which step independently proves the effect of source-side egress?
7. When both positive and negative tests time out, what status should be recorded instead of PASS?
8. Why does a successful DNS check not prove TCP/443 to an external endpoint is allowed?
9. When targeting external endpoints with changing IPs, what is the weakness of static `ipBlock` NetworkPolicies?
10. How can a newly added `allow-all` policy affect an earlier default-deny policy?
11. Why must `hostNetwork`, NAT, IPv6, and cluster-external sources be tested separately from Pod↔Pod?
12. If the CNI provides no deny verdict, how should evidence limitations be reported?
13. When a policy change breaks a legitimate path, in what order should you troubleshoot before adding rules?
14. What details must be recorded to reproduce and review a `PASS — DENY` result?

## References

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod selection, `policyTypes`, allow rules, node traffic, and NAT considerations.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): Service VIPs, endpoints, and Service types.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): name resolution and Pod DNS configuration.
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/): debugging DNS, Services, and endpoints.
- [Docker — Publishing and exposing ports](https://docs.docker.com/engine/network/port-publishing/): host port bindings, network scopes, and loopback caveats.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): container connectivity on bridge networks.

**Key takeaway:** Container network security is never proven merely by "having a NetworkPolicy". You must **prove valid paths work, invalid paths fail to pass, and establish root cause via controlled testing**. Verify exact sources, destinations, protocols, ports, both ingress/egress, and relevant DNS/NAT/host-network paths; retain evidence so policies remain verifiable and improvable in operations.
