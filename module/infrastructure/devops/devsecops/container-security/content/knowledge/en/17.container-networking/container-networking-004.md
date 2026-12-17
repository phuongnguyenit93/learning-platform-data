# Network Segmentation Between Container Groups

> **Chapter:** Container Networking  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Container security does not stop at image design, CVE scanning, SBOM, signatures, secrets, or registries. Once workloads run, **the network paths between them** determine how far a compromised container can scan, move laterally, reach data services, or exfiltrate information. This lesson focuses on designing and **practically verifying** network segmentation in Docker and Kubernetes.

## Learning Objectives

After this lesson, learners can:

1. Distinguish network namespaces, Docker bridges, Docker Compose networks, Kubernetes namespaces, Services, and NetworkPolicies; know what protection boundaries each mechanism provides and **does not** provide.
2. Build a **source → destination → protocol/port → justification** matrix, grouping containers by exposure, data sensitivity, privileges, team, and environment.
3. Apply a **default deny, minimal allow** strategy for both ingress and egress; explain East–West and North–South traffic paths.
4. Accurately understand Kubernetes NetworkPolicy: CNI enforcement requirements, `podSelector`/`namespaceSelector`, AND/OR logic, additive policies, DNS handling, and hostNetwork/Service NAT limitations.
5. Complete two Docker/Kubernetes labs and a policy verification lab with explainable **allow** and **deny** outcomes, without confusing a "dead service" with a "policy block".
6. Integrate segmentation into CI/GitOps, protect labels/roles, and establish observation, investigation, and response workflows when lateral movement is detected.

**Scope:** Examples assume Linux containers, Docker Engine/Compose, and Kubernetes running a CNI that supports standard NetworkPolicy. Do not apply labs to production or modify others' namespaces. Standard Kubernetes NetworkPolicy primarily controls L3/L4 network traffic: it **does not by itself** replace mTLS, authN/authZ, WAF, secrets management, seccomp, or image provenance verification.

## 1. Why Network Segmentation Matters

A system has three groups:

- **Front:** receives external requests, high exposure level.
- **API/worker:** processes business logic and calls data services.
- **Data:** databases, caches, or sensitive storage that have no business need to receive direct requests from the frontend.

If every container sits on a single flat network, an RCE vulnerability in the frontend gives an attacker the opportunity to probe internal addresses, test database ports, reach the control plane, or abuse administrative endpoints. Even if every image is signed and scanned for CVEs, a component can still be compromised through a new vulnerability, a leaked credential, or excessive application permissions.

~~~mermaid
flowchart LR
    U["Client / Internet"] --> G["Gateway / Ingress"]
    subgraph F["FRONT Group"]
      W["Frontend"]
    end
    subgraph A["API Group"]
      P["API service"]
    end
    subgraph D["DATA Group"]
      DB[("Database")]
    end
    G --> W
    W -->|"TCP 8080 ALLOW"| P
    P -->|"TCP 5432 ALLOW"| DB
    W -.->|"DENY direct connection"| DB
    DB -.->|"DENY unnecessary outbound"| U
~~~

**The right goal:** Each workload can connect only to the destinations serving its business function, not blocking everything. Segmentation reduces the *blast radius* after compromise and aids investigation via anomalous traffic.

**Limitation:** If the frontend is allowed to call the API and the API lacks auth/authorization checks, an attacker in the frontend can still abuse the allowed path itself. Defense in depth is required.

## 2. Start from a Flow Matrix, Not from YAML

| Source | Destination | Protocol/port (example) | Justification | Decision |
| --- | --- | --- | --- | --- |
| Internet via Gateway | Front | HTTPS 443 at Gateway | User access | ALLOW at protected entry point |
| Front | API | TCP 8080 | Business calls | ALLOW, with application auth |
| Front | Data | TCP 5432 | No direct need | DENY |
| API | Data | TCP 5432 | Database queries | ALLOW, TLS and least-privilege DB credentials |
| Pod | Internal DNS | UDP/TCP 53 | Service name resolution | ALLOW to actual resolver |
| Data | Internet | Any | No normal need | DENY by default |
| App | Cloud metadata/host admin | Per environment | Not part of business flow | DENY or protect separately |
| Monitoring | Metrics endpoint | Approved exporter port | Telemetry collection | ALLOW scoped separately |
| Batch job | Internal API | Corresponding service port | Task processing | ALLOW only if truly needed |

**Ports are illustrative only.** In the Kubernetes lab, the "database" is **simulated using HTTP on TCP 8080**, without deploying a real database or real secrets.

### 2.1. Grouping by Risk

Consider:

1. Exposure: public, internal, batch, management plane.
2. Sensitivity level: PII, payments, signing keys, secrets, or public data only.
3. Post-exploitation permissions: Kubernetes service account, IAM, network egress, host mounts, data write permissions.
4. Environment: dev/staging/prod and independent owners.
5. Data paths: API, webhooks, queues, DNS, monitoring, backups, control plane, and Internet egress.

Do not assume a namespace named `payments` or a label `team=backend` is a security boundary by itself. Rule enforcement and governed label-editing permissions are required.

### 2.2. East–West and North–South

- **North–South:** external requests via Gateway/Ingress/LB to a Pod, or Pod egress to external networks.
- **East–West:** Pod/frontend calling Pod/API, API calling database, service mesh calling control plane, and traffic between nodes/namespaces.

A strong perimeter firewall does not mean East–West traffic is safe. A compromised account can be used entirely inside the cluster without passing through an Internet-facing firewall.

## 3. Docker: Network Namespaces and Bridge Boundaries

### 3.1. What Is a User-Defined Bridge For?

A standard Linux container has its own network namespace, interfaces, and routing table. A Docker bridge creates a virtual network connecting containers into a shared communication domain. With a user-defined bridge, containers on the same network can use Docker DNS by name to call one another.

**However, bridge membership does not restrict traffic to a single port:** Containers on the same user-defined bridge can typically connect to any listening service port on peer containers unless additional firewall/policies exist. Therefore, separate groups that do not need to communicate into distinct networks.

| Docker Mode | Effect | Warning |
| --- | --- | --- |
| Default `bridge` | Default network when no other network is chosen | Easily groups unrelated workloads together |
| User-defined bridge | Name-based DNS, per-network membership management | Containers on the same bridge can reach many ports |
| `--network none` | No network connectivity outside the network namespace | For offline jobs |
| `--network host` | Shares the host network namespace on Linux | Removes many container network boundaries |
| Compose `internal: true` | Restricts direct connectivity outside the network per Docker | Does not fully protect against host or multi-NIC containers |
| `-p HOST:CONTAINER` / `ports` | Publishes a port to the host | Broad binding can expose services |

An API attached to both the front network and data network can communicate with both frontend and database. It **does not automatically enable IP routing** for arbitrary packets between the two bridges, but the application inside can relay data. If the API is compromised, it becomes a convenient lateral movement pivot.

### 3.2. Dangerous Misconceptions

- `EXPOSE 8080` in a Dockerfile is metadata; it **does not** open a host port and is not a firewall blocking other ports.
- Compose `expose` is not equivalent to a NetworkPolicy: containers on the same network can still reach other listening ports.
- `ports: ["8080:8080"]` can publish broadly without a specific host bind IP; host firewalls, TLS/reverse proxies, and engine evaluation are required.
- `internal: true` does not replace separating Docker daemon privileges, host firewalls, egress restrictions at other layers, or protecting multi-homed containers.
- Do not mount the Docker socket into ordinary applications; Docker daemon control privileges can bypass almost all container boundaries.

## 4. Kubernetes: A Namespace Is Not a Firewall

Kubernetes Namespaces organize resources, scope many API objects, and anchor RBAC. **Pods in two different namespaces can usually still communicate over the network** unless a NetworkPolicy or other firewall restricts them.

A Kubernetes Service `type: ClusterIP` provides cluster-internal addressing/discovery; it **does not** prove that a service is callable only by Pods in the same namespace or that requests are authenticated.

### 4.1. NetworkPolicy Is an Allow-List for Selected Pods

Standard NetworkPolicy:

- Is created **inside a namespace**, selecting Pods in that namespace via `spec.podSelector`.
- Describes allowed `Ingress` and/or `Egress` to/from the selected Pods.
- Has no rule precedence order like "explicit deny overrides allow" in the basic NetworkPolicy API.
- Allows a Pod to be selected by multiple policies; allow rules are **unioned (additive)**.
- Requires a **CNI that supports enforcement**; the API server accepting a policy does not mean the dataplane drops packets.

### 4.2. From Default-Allow to Isolated

If no policy selects a Pod for a given traffic direction, that direction is generally **allowed by default** (within infrastructure/CNI limits). Once an `Ingress` policy selects a Pod, the Pod's ingress is isolated and only connections matching at least one allow rule are accepted. The same applies to `Egress`.

**When both source and destination are isolated**, a connection succeeds only if **the source's egress** and **the destination's ingress** both allow it. This is why writing a policy only for the database while forgetting API egress can break application connectivity.

## 5. NetworkPolicy: Mastering Selectors and Default Deny

### 5.1. Denying Both Ingress and Egress by Default

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: example-zone
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

`podSelector: {}` selects every Pod in namespace `example-zone`. `ingress: []` and `egress: []` **add no allow rules**. When no other policies exist, the result is default deny. However, if another policy grants access, traffic matching that other policy **still passes**.

In particular, `ingress: - {}` and `egress: - {}` **open up all sources/destinations** for that direction, **unlike** an empty array `[]`.

### 5.2. AND and OR for Peer Selectors

**AND: both namespace and Pod must match within the same peer.**

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        segment: front
    podSelector:
      matchLabels:
        role: web
~~~

**OR: two separate peers** — any Pod in namespace `segment=front` **or** a Pod with `role=web` in the NetworkPolicy's own namespace:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        segment: front
  - podSelector:
      matchLabels:
        role: web
~~~

A single indentation mistake can open access to an entire namespace, so rendered YAML must be reviewed and covered by negative tests.

### 5.3. Reference Table When Reading Rules

| Component | Meaning | Risk |
| --- | --- | --- |
| `spec.podSelector` | Selects Pods to which the policy applies | Overly broad selector or wrong label |
| `ingress[].from` | Selects allowed sources | Using `namespaceSelector: {}` for all namespaces |
| `egress[].to` | Selects allowed destinations | Opening `0.0.0.0/0` unnecessarily |
| `ports[].port` | **Destination** port of the connection | Confusing with ephemeral source port |
| `ipBlock` | Source/destination CIDR, optionally with `except` | Depends on NAT paths and how CNI enforces it |
| `policyTypes` | Enables ingress/egress isolation | Enabling only Ingress while assuming egress is blocked |
| `podSelector: {}` | Selects all Pods in the policy namespace | An allow rule may apply to more Pods than intended |

**Important on identity:** Role/segment labels have control value only when unauthorized users and service accounts cannot modify labels themselves or create Pods claiming trusted identities. Label governance must be protected via RBAC and admission control.

## 6. Operational Limitations and Additional Controls

### 6.1. DNS Is an Egress Path

Applications commonly access `api.namespace.svc.cluster.local`. If default-deny egress is enabled without accounting for DNS, the application may fail to resolve names even when the IP path to the API is allowed.

DNS typically uses UDP 53 and may use TCP 53. **However**, the actual resolver may be CoreDNS, NodeLocal DNSCache, a DNS proxy sidecar, or another service. Before writing an allow rule, inspect `/etc/resolv.conf`, DNS Services/Pods, labels, and CNI behavior. Do not open UDP/TCP 53 to the entire Internet just to "fix" the error.

### 6.2. NetworkPolicy Does Not Authenticate Applications

An L3/L4 policy for web→API on port 8080 does not decide who may call the `/admin` endpoint. AuthN/authZ, mTLS with service identity, API gateway/service mesh authorization, or in-app request checks are needed. mTLS provides authentication and encryption when configured properly, yet still does not replace deny-by-default network policies.

### 6.3. CNI, Service NAT, and Host Traffic

- Pod traffic from **nodes/kubelet**, certain hostNetwork paths, local host services, and CNI traffic handling may have exceptions compared to pure policy assumptions.
- Kubernetes `hostNetwork: true` puts a Pod in the host network namespace; restrict it with Pod Security/admission and host firewalls.
- Service ClusterIP, NodePort, LoadBalancer, ingress proxies, and egress gateways can perform DNAT/SNAT; `ipBlock` behavior in NetworkPolicy may vary across CNIs depending on whether policy is enforced pre- or post-NAT.
- Cloud metadata endpoints, control-plane routes, node-local DNS, dual-stack IPv4/IPv6, multi-cluster, and host firewalls must be evaluated separately.
- Cilium/Calico/Antrea may provide advanced CRDs for L7, FQDN, global policies, and logging; **do not** treat those CRDs as standard NetworkPolicy capabilities.

### 6.4. Policies Must Be Protected Against Unauthorized Changes

An actor with permission to edit NetworkPolicies, namespace labels, Pod labels, or CNI-level policies can open network paths. Segregate administrative privileges, enable API auditing, review via GitOps, restrict `create/update pods`, and prevent tenants from self-assigning `segment=data`.

## 7. Lab A — Docker Compose: Separating Front and Data Networks

**Goal:** Observe `web` sharing a network with `api`, `api` sharing a network with `data`, while `web` is not on the `data` network. This is a **topology** lab, not granular per-port deny enforcement.

**Prerequisites:** Docker Engine running Linux containers, Docker Compose v2, Bash/WSL shell, permission to pull `busybox:1.36`. Perform only on your sandbox Docker daemon.

### Step 1. Create Directory and Compose File

~~~bash
mkdir -p "$HOME/seg-compose-lab"
cd "$HOME/seg-compose-lab"

# Do not overwrite a colleague's existing compose.yaml.
cat > compose.yaml <<'YAML'
services:
  web:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks: [front]
  api:
    image: busybox:1.36
    command:
      - sh
      - -ec
      - |
        mkdir -p /tmp/site
        printf 'API_OK\n' > /tmp/site/index.html
        exec httpd -f -p 8080 -h /tmp/site
    networks: [front, data]
  db-demo:
    image: busybox:1.36
    command:
      - sh
      - -ec
      - |
        mkdir -p /tmp/site
        printf 'DATA_OK\n' > /tmp/site/index.html
        exec httpd -f -p 8080 -h /tmp/site
    networks: [data]

networks:
  front:
    internal: true
  data:
    internal: true
YAML

docker compose config
docker compose up -d
docker compose ps
~~~

`db-demo` is a **simulated** HTTP database server so no real credentials are needed. The file defines no `ports`, so endpoints are not published to the host. `internal: true` restricts external network connectivity per Docker design, but does not guarantee blocking all access from the host or via a dual-homed API.

### Step 2. Verify Allowed Paths

~~~bash
docker compose exec -T web \
  wget -q -T 3 -O - http://api:8080/

docker compose exec -T api \
  wget -q -T 3 -O - http://db-demo:8080/
~~~

**Expected:** `API_OK` then `DATA_OK`. If the image or environment lacks BusyBox `httpd`/`wget` applets, check `docker compose logs`; do not publish the database to the host to fix the test.

### Step 3. Verify Disallowed Path

~~~bash
if docker compose exec -T web \
  wget -q -T 3 -O - http://db-demo:8080/ \
  >/dev/null 2>&1; then
  echo "FAIL: web reached db directly" >&2
  exit 1
else
  echo "PASS: web cannot reach db-demo by service name"
fi

docker compose ps
docker network ls --filter label=com.docker.compose.network
~~~

**Explanation:** `web` only has membership on the `front` bridge, so it typically has no Docker DNS record for `db-demo`. A failing **name-based** check can also be due to DNS rather than proving IP routing is impossible; if a strong boundary is required, additionally test IP connectivity and host firewall rules in an authorized environment. This is not a complete substitute for microsegmentation.

### Step 4. Clean Up the Lab

~~~bash
# Run only from the lab directory, on an authorized Docker daemon.
docker compose down
~~~

Do not use `docker system prune` or `docker network prune` as they affect other containers. In production, also consider non-root, read-only rootfs, capability drops, image digests, TLS, and Docker daemon permissions.

## 8. Lab B — Kubernetes: Three Groups (Front, API, and Data)

**Goal:** Demonstrate switching from a flat network to default deny, then opening exactly two flows (`front/web → api/api` and `api/api → data/db-demo`) while rejecting `front/web → data/db-demo` and `front/observer → api/api`.

**Prerequisites:** A **sandbox** cluster with a CNI enforcing NetworkPolicy, `kubectl`, and permissions to create three namespaces, Pods, and NetworkPolicies. If you lack namespace creation permissions, ask an administrator to provision test namespaces confirmed to belong to your team; do not modify production namespaces. Do not use real databases or secrets.

### Step 1. Inspect the Cluster and Create Lab Namespaces

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# Run the next steps only if the context is an authorized sandbox cluster.
mkdir -p "$HOME/seg-k8s-lab"
cd "$HOME/seg-k8s-lab"

cat > namespaces.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: seg-lab-front
  labels:
    owner: seg-network-lab
    segment: front
---
apiVersion: v1
kind: Namespace
metadata:
  name: seg-lab-api
  labels:
    owner: seg-network-lab
    segment: api
---
apiVersion: v1
kind: Namespace
metadata:
  name: seg-lab-data
  labels:
    owner: seg-network-lab
    segment: data
YAML

kubectl apply --dry-run=client -f namespaces.yaml
kubectl apply -f namespaces.yaml
kubectl get namespaces -l owner=seg-network-lab --show-labels
~~~

**Semantics:** `segment` will be selected by NetworkPolicy. This label is an example; production must separate permission to update namespace labels from routine deployment permissions. Stop if any of the namespaces above already exist and contain resources not belonging to this lab.

### Step 2. Create Four Secretless Pods

The two Pods `api` and `db-demo` run a BusyBox HTTP server returning a fixed string on TCP 8080, without running a real database. `web` and `observer` only generate test traffic.

~~~bash
cat > pods.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: seg-lab-front
  labels:
    role: web
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: observer
  namespace: seg-lab-front
  labels:
    role: observer
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: api
  namespace: seg-lab-api
  labels:
    role: api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          printf 'API_OK\n' > /tmp/index.html
          exec httpd -f -p 8080 -h /tmp
      ports:
        - containerPort: 8080
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: db-demo
  namespace: seg-lab-data
  labels:
    role: db
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          printf 'DATA_OK\n' > /tmp/index.html
          exec httpd -f -p 8080 -h /tmp
      ports:
        - containerPort: 8080
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
YAML

kubectl apply -f pods.yaml
kubectl wait -n seg-lab-front --for=condition=Ready pod/web --timeout=120s
kubectl wait -n seg-lab-front --for=condition=Ready pod/observer --timeout=120s
kubectl wait -n seg-lab-api --for=condition=Ready pod/api --timeout=120s
kubectl wait -n seg-lab-data --for=condition=Ready pod/db-demo --timeout=120s
~~~

**Note:** `busybox:1.36` is a tag used for the lab; real releases require scanned/signed images pinned by digest. If the cluster forbids unpinned tags, use an administrator-approved digest, **do not** disable admission control. `emptyDir` in the servers allows creating `index.html` while keeping the root filesystem read-only; `fsGroup` requires appropriate runtime support.

### Step 3. Baseline Before Applying Policies

~~~bash
API_IP="$(kubectl get pod -n seg-lab-api api \
  -o jsonpath='{.status.podIP}')"
DATA_IP="$(kubectl get pod -n seg-lab-data db-demo \
  -o jsonpath='{.status.podIP}')"

test -n "$API_IP" && test -n "$DATA_IP"
printf 'API_IP=%s DATA_IP=%s\n' "$API_IP" "$DATA_IP"

# A typical CNI without policies will allow all four flows.
kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"
kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/"
kubectl exec -n seg-lab-front observer -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"
kubectl exec -n seg-lab-api api -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/"
~~~

**Expected result:** Requests to API return `API_OK`, and to data return `DATA_OK`. If anything already fails **before setting policies**, do not report "NetworkPolicy blocked successfully"; investigate the network plugin, pre-existing firewalls, Pod readiness, application listeners, and `exec` permissions. Using Pod IPs separates DNS issues from network policy issues in the lab.

### Step 4. Default Deny All Three Namespaces and Open Only Two Paths

~~~bash
cat > policies.yaml <<'YAML'
# FRONT: deny inbound/outbound for all Pods.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: seg-lab-front
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# API: deny inbound/outbound.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: seg-lab-api
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# DATA: deny inbound/outbound.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: seg-lab-data
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
---
# web allowed to call api/role=api on TCP 8080.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-to-api-egress
  namespace: seg-lab-front
spec:
  podSelector:
    matchLabels:
      role: web
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              segment: api
          podSelector:
            matchLabels:
              role: api
      ports:
        - protocol: TCP
          port: 8080
---
# api accepts only from front/role=web.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-web-ingress
  namespace: seg-lab-api
spec:
  podSelector:
    matchLabels:
      role: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              segment: front
          podSelector:
            matchLabels:
              role: web
      ports:
        - protocol: TCP
          port: 8080
---
# api allowed to call data/role=db on TCP 8080.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-data-egress
  namespace: seg-lab-api
spec:
  podSelector:
    matchLabels:
      role: api
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              segment: data
          podSelector:
            matchLabels:
              role: db
      ports:
        - protocol: TCP
          port: 8080
---
# data accepts only from api/role=api.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: data-from-api-ingress
  namespace: seg-lab-data
spec:
  podSelector:
    matchLabels:
      role: db
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              segment: api
          podSelector:
            matchLabels:
              role: api
      ports:
        - protocol: TCP
          port: 8080
YAML

kubectl apply --dry-run=client -f policies.yaml
kubectl apply -f policies.yaml
~~~

The seven policies consist of **three default-deny and four allow** policies. There are no rules for `observer`, `web → data`, or data egress. In some CNIs, dataplane updates are not instantaneous; check policies, logs, and connectivity after state convergence.

### Step 5. Positive Tests: Both Business Paths Still Work

~~~bash
kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$API_IP:8080/"

kubectl exec -n seg-lab-api api -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/"
~~~

**Expected:** `API_OK` and `DATA_OK`. If valid paths do not work, the criteria for security PASS are not yet met; inspect `from/to`, both ingress/egress policies, ports, labels, Pod health, and CNI logs.

### Step 6. Negative Tests: Both Out-of-Policy Paths Are Denied

~~~bash
if kubectl exec -n seg-lab-front web -- \
  wget -q -T 3 -O - "http://$DATA_IP:8080/" \
  >/dev/null 2>&1; then
  echo "FAIL: frontend reached data directly" >&2
  exit 1
else
  echo "PASS: frontend cannot reach data directly"
fi

if kubectl exec -n seg-lab-front observer -- \
  wget -q -T 3 -O - "http://$API_IP:8080/" \
  >/dev/null 2>&1; then
  echo "FAIL: unapproved Pod reached API" >&2
  exit 1
else
  echo "PASS: unapproved Pod cannot reach API"
fi
~~~

**Expected results:**

| Source | Destination | Before Policy | After Policy |
| --- | --- | --- | --- |
| `front/web` | `api/api:8080` | ALLOW | **ALLOW** |
| `api/api` | `data/db-demo:8080` | ALLOW | **ALLOW** |
| `front/web` | `data/db-demo:8080` | ALLOW | **DENY** |
| `front/observer` | `api/api:8080` | ALLOW | **DENY** |

A timeout error could also come from a dead Pod or broken routing. Concluding **denied by policy** requires combining a working baseline, working positive controls, correct selectors/labels, and CNI drop traces if supported by the plugin.

### Step 7. Inspect Policies and Clean Up the Sandbox

~~~bash
kubectl get networkpolicy -n seg-lab-front
kubectl get networkpolicy -n seg-lab-api
kubectl get networkpolicy -n seg-lab-data

# Delete only resources created by this lab.
kubectl delete -f policies.yaml
kubectl delete -f pods.yaml

# Delete namespaces only if certain they are dedicated to the lab
# and contain no colleagues' or other resources.
kubectl delete -f namespaces.yaml
~~~

Do not use `kubectl delete networkpolicy --all -A`. Cleaning up policies before Pods temporarily reopens the network in the sandbox; in real systems, do not do this without confirming impact.

## 9. Lab C — DNS, Selector Analysis, and Checking Overly Broad Policies

**Goal:** Fix legitimate connections broken by blocked DNS without opening egress to the entire Internet; spot `AND → OR` mistakes and unintentionally broad policies.

### 9.1. Identify the Actual DNS Resolver

Lab B used Pod IPs to avoid DNS dependency. For applications using names like `api.seg-lab-api.svc.cluster.local`, check:

~~~bash
kubectl get service -n kube-system
kubectl get pods -n kube-system --show-labels

# Only while the demo Pod still exists:
kubectl exec -n seg-lab-front web -- cat /etc/resolv.conf
~~~

If DNS runs via CoreDNS Pods in `kube-system` labeled `k8s-app=kube-dns`, an example policy **must be adjusted after actual inspection**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-coredns
  namespace: seg-lab-front
spec:
  podSelector: {}
  policyTypes: [Egress]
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
~~~

**Do not apply verbatim if the cluster uses NodeLocal DNSCache**, a hostNetwork DNS proxy, or different labels. The route to the DNS server Service IP may undergo NAT/CNI handling; verify the resolver, policy enforcement, and real DNS requests, then create policies per namespace needing DNS. Do not open `0.0.0.0/0:53` just to make the error disappear.

### 9.2. Audit Existing NetworkPolicies

~~~bash
# Read-only, requires list NetworkPolicy permissions within authorized scope.
kubectl get networkpolicies -A -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      ((.spec.policyTypes // []) | join(",")),
      ((.spec.podSelector.matchLabels // {}) | tostring)
    ] | @tsv
  '

kubectl get networkpolicy -n seg-lab-api -o yaml
~~~

Look for signs like `ingress: - {}`, `egress: - {}`, peer `namespaceSelector: {}`, `ipBlock 0.0.0.0/0`, allow policies selecting all Pods, or modified selectors.

### 9.3. Four Reasoning Exercises to Master

1. If a new policy grants every `role=web` Pod **egress everywhere**, does the old default-deny egress still block it? **No** — NetworkPolicy is an additive allow-list; the new policy opens what it permits.
2. If an AND peer is changed into two separate peers, what happens? **OR** may allow every Pod in the `front` namespace instead of only `role=web`.
3. If `observer` can edit its label to `role=web`, is there a risk of accessing the API? **Yes**, because policy relies on labels; labels must be governed via RBAC/admission.
4. If default-deny in the `data` namespace is deleted while keeping the ingress policy selecting `role=db`, is the DB's inbound opened? **Not automatically**, because the ingress policy still selects DB. However, other unselected Pods may become open again; DB egress may also open if no egress policy selects it.

**PASS criteria:** Recognize overly broad policies, use AND/OR selectors properly, choose DNS resolvers based on actual infrastructure instead of copying templates, and understand why policies must still be enforced on the dataplane.

## 10. Observing and Diagnosing Live Traffic

### 10.1. Evidence to Collect

| Question | Evidence Source | Limitation |
| --- | --- | --- |
| Which Pod runs at that IP? | `kubectl get pods -o wide`, metadata, node | Pod IPs change on rollout |
| Which group does the Namespace/Pod belong to? | Labels, RBAC, and admission logs | Labels can be changed by high-privilege actors |
| Which rules select the Pod? | `kubectl describe networkpolicy`, GitOps manifests | API object does not prove dataplane state |
| Are packets allowed or dropped? | CNI flow logs, Hubble/Calico/Antrea observability | Not all CNIs provide the same log detail |
| Is the application request valid? | Access logs, auth/authorization audit, mTLS identity | L3/L4 policy cannot inspect business payload |
| Did DNS/Service alter the flow? | DNS logs, Endpoints/EndpointSlice, LB/gateway, CNI docs | NAT and resolvers have implementation specifics |
| Is there lateral movement? | Runtime/eBPF/EDR, DNS, process/network, and SIEM | Absence of alerts does not prove safety |

### 10.2. Safe Observation Commands

~~~bash
kubectl get pods -A -o wide
kubectl get namespaces --show-labels
kubectl get networkpolicy -A
kubectl describe networkpolicy -n seg-lab-api api-from-web-ingress
kubectl get pod -n seg-lab-api api \
  -o jsonpath='{.status.podIP}{"\n"}'
~~~

These commands are read-only. Organizations should restrict scope/RBAC and avoid printing sensitive IPs or namespaces into public logs/chats.

### 10.3. Troubleshooting Timeouts Without Breaking Policy

1. Identify **source Pod/namespace, destination Pod/namespace/IP, protocol, port**, timestamp, and actual path.
2. Verify Pod Ready status, listening service, container logs, and test localhost/positive controls.
3. Check Pod and namespace labels/selectors; analyze AND/OR properly.
4. Check **both source egress and destination ingress** if both have isolation.
5. Check DNS, Service endpoints, NAT, ingress controller, and hostNetwork/node-local traffic.
6. Correlate CNI flow logs or authorized trace tools; confirm the active policy has reconciled.
7. Add only the **minimal** missing rule for the required flow and re-run positive/negative tests.

Do not fix timeouts with `egress: - {}`, deleting all default-deny policies, or switching Pods to hostNetwork or privileged for a "quick fix".

## 11. Integrating Network Segmentation into CI/CD and GitOps

~~~mermaid
flowchart LR
    M["Threat model<br/>flow matrix"] --> Y["NetworkPolicy YAML<br/>in Git"]
    Y --> L["Schema + security review<br/>AND/OR, labels, ports"]
    L --> T["CNI sandbox tests<br/>ALLOW + DENY"]
    T --> A["AppSec / SRE approval"]
    A --> D["GitOps rollout<br/>by group"]
    D --> O["Flow logs & alerts<br/>SLO monitoring"]
    O --> R["Review on changes to<br/>workload/CNI/traffic"]
~~~

### 11.1. CI Rules to Enforce

- Workload namespaces have segmentation policies and designed default-deny; list exceptions with owners.
- No unapproved `namespaceSelector: {}`, `ipBlock: 0.0.0.0/0`, or allow-all rules.
- `podSelector` and `namespaceSelector` select organization-managed labels, not arbitrary user-defined labels.
- Allow rules document source, destination, protocol/port, purpose, and review cadence.
- CI tests both **paths that must succeed** and **paths that must fail**, not just `kubectl apply --dry-run`.
- Verify DNS, metrics, ingress gateway, control plane, and health checks on the actual CNI/version in use.
- When an image changes digest, platform, sidecar, or business flows, re-validate the connectivity matrix.
- Do not grant release bots permission to edit all policies/namespace labels if they only need to deploy workloads.

### 11.2. Controlled Rollout

1. Inventory and record legitimate traffic; do not automatically allow all previously observed traffic, as it may include erroneous or malicious access.
2. Author policies in a sandbox, test allow/deny, and measure latency, retries, DNS, and SLOs.
3. Roll out per namespace/group with an owner and a rollback plan.
4. Monitor drops, exceptions, service availability, and audit policy changes.
5. Remove unused rules; re-evaluate after CNI, cloud infrastructure, service mesh, and authentication changes.

**Note:** Standard NetworkPolicy **has no universal audit-only mode**. Some CNIs support observe/audit via custom CRDs, but you must not write `audit: true` in the standard NetworkPolicy API and claim enforcement is in place.

## 12. Technical Edge Cases Requiring Separate Verification

### 12.1. ClusterIP/NodePort/LoadBalancer and Service NAT

When a client accesses `api.svc.cluster.local`, traffic may pass through Service ClusterIP and undergo DNAT to a Pod. NetworkPolicy with `ipBlock` may interact differently with NAT depending on the CNI/dataplane. For **internal Pod-to-Pod** traffic, prefer Pod/namespace selectors instead of hard-coding ClusterIP CIDRs where appropriate, and test on a real cluster.

### 12.2. External FQDN Egress

Standard Kubernetes NetworkPolicy cannot natively express allowing `api.vendor.example` by FQDN. `ipBlock` uses CIDRs; domains can change IPs or sit behind CDNs. When domain-level controls are needed, use an egress proxy/gateway or CNI/service mesh-specific capabilities, verifying DNS and TLS.

### 12.3. Gateways, Service Meshes, and Sidecars

Ingress/Gateway controllers have their own Pods/namespaces/ports. Backend policies must allow the exact gateway identity and path to the Pod; if an LB/Node alters IPs, understand the CNI before allowing CIDRs. Service meshes introduce sidecars and control-plane connections that must be inventoried, not just application ports.

### 12.4. Dual-Stack, Host, and Multi-Cluster

If the cluster runs IPv4+IPv6, verify both address families. HostNetwork, host ports, node-local services, cloud metadata, egress NAT, CNI overlays, and multi-cluster routing may require additional policies beyond standard NetworkPolicy. A policy valid in YAML without a host firewall can still leave bypass paths open.

## 13. Incident Response When Lateral Movement Is Detected

**Scenario:** A runtime sensor records the frontend attempting to connect to numerous data Pods outside the flow matrix.

1. **Triage:** determine whether this is an authorized health check/load test or scanning behavior. Capture image digest, Pod, namespace, process, destination, and timestamp.
2. **Preserve evidence:** API audit logs, NetworkPolicy events, CNI flows, DNS logs, runtime/EDR telemetry, and registry/release records. Do not delete data or Pods before following the appropriate forensic procedure.
3. **Contain the path:** is there an allow-all policy, spoofed label, hostNetwork/hostPath, abused CNI privilege, or out-of-cluster path?
4. **Reduce exposure:** isolate the workload, revoke/rotate secrets or reduce IAM per incident policy, and assess service impact.
5. **Verify:** re-run negative tests, keep positive controls working, check CNI drops, and confirm the API→data path still works if permitted.
6. **Assess impact:** investigate credential/data access, service account permissions, persistence, external egress, and potential node/host compromise.
7. **Recover:** deploy a trusted artifact by digest, patch the application/CVE, update RBAC, admission, and reviewed policies; document root cause and run tabletop drills.

NetworkPolicy does not remove host persistence, does not revoke leaked credentials, and does not prevent API abuse over an allowed port. Coordinate with container incident response, secrets management, and application security.

## 14. Pre-Release Network Segmentation Checklist

| Item | Question | PASS Evidence |
| --- | --- | --- |
| Threat model | Do trust groups and paths have owners? | Approved flow matrix |
| Default deny | Are ingress/egress isolated for Pods needing protection? | Policy selectors and CNI tests |
| CNI | Does the plugin enforce NetworkPolicy? | CNI docs + negative connection test |
| Selectors | Is AND/OR used correctly? | Rendered YAML review + test cases |
| Label ownership | Who can create/edit `role` and `segment`? | Audited RBAC/admission |
| Ingress | Are only legitimate entry points/callers allowed in? | Positive/negative tests |
| Egress | Can front not reach data/external targets unnecessarily? | Traffic tests + flow logs |
| DNS | Are resolvers and UDP/TCP 53 allowed with proper scope? | DNS query tests, policy logs |
| Service/NAT | Do Gateway/Service routes avoid bypassing policy? | Tests along real paths |
| Host/node | Are hostNetwork, privileged, and node metadata restricted? | Pod Security/host controls |
| App identity | Do mTLS/authZ protect allowed traffic too? | Auth/security tests |
| Image | Are artifacts scanned/SBOM/signed and deployed by digest? | Release gate report |
| Availability | Do policies avoid breaking valid flows or SLOs? | Integration/canary metrics |
| Incident | Is there a runbook for investigating lateral movement? | Playbook and drills |
| Continuous review | Are there alerts on policy/label changes and CNI upgrades? | GitOps/audit and owner |

**Lesson passed when:** You can explain and demonstrate that front calls only API, API calls data, and front cannot call data; distinguish Docker topology from Kubernetes policy; verify ingress/egress, AND/OR selectors, and confirm enforcement on a real CNI.

## 15. Self-Assessment Questions

**Question 1.** Does splitting frontend and database into two Kubernetes namespaces automatically prevent access?

**Question 2.** Does a successful `kubectl apply -f policy.yaml` prove packets are blocked?

**Question 3.** Why must the source allow egress and the destination allow ingress when both are isolated?

**Question 4.** How do two selectors in the same `from` element differ from two separate elements?

**Question 5.** Given a default-deny policy and an added allow-all egress policy for the same Pod, what traffic is accepted?

**Question 6.** Why does Docker `EXPOSE 5432` not create microsegmentation?

**Question 7.** What is the risk of an API attached to both the `front` and `data` networks in Compose?

**Question 8.** When default-deny breaks DNS, should you immediately open UDP 53 to the Internet?

**Question 9.** Can a Pod that labels itself `role=api` slip into a NetworkPolicy?

**Question 10.** Why can `ipBlock` with ClusterIP behave differently depending on the CNI?

**Question 11.** A policy specifies only `Egress`, with no `Ingress` policy selecting the Pod. Is inbound traffic blocked by default?

**Question 12.** Can standard NetworkPolicy be used to allow only HTTP GET `/health` while blocking `/admin`?

### Suggested Answers

1. **No.** A namespace is an organizational/RBAC scope, not a default firewall.
2. **Not yet.** CNI enforcement and negative/positive connectivity tests are required.
3. Because NetworkPolicy isolates each direction independently; both sides must allow the corresponding flow.
4. Same peer is **AND**; two peers are **OR**, which can widen permitted sources.
5. The new allow-all egress allows the Pod to send to whatever that policy permits; default deny does not override allow.
6. `EXPOSE` is only metadata; segmentation must be at network membership/policy/firewall layers.
7. The API can reach both networks, acting as an application bridge and increasing blast radius if compromised.
8. **No.** Identify the actual resolver, write policy targeting the exact DNS Pods/NodeLocal per CNI, and scope UDP/TCP 53 narrowly.
9. **Possibly.** Because selectors use labels, RBAC/admission must control who can modify labels.
10. DNAT/SNAT and enforcement points differ; real application paths must be tested.
11. **No.** Without an Ingress policy selecting the Pod, ingress is not isolated for that direction.
12. **Not directly.** Use an L7 gateway/service mesh authorization or application auth logic.

## 16. References

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): isolation, ingress/egress, additive policies, selectors, and limitations.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): organizing resources and labels.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, Service routing, and connecting to Pods.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS resolution inside a cluster.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hostNetwork, privileged, and Pod controls.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and how containers communicate.
- [Docker — Networking overview](https://docs.docker.com/engine/network/): network modes and publishing.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): Compose service DNS, networks, and membership.
- [Docker Compose — Networks reference](https://docs.docker.com/reference/compose-file/networks/): declaring `internal` and private networks.
- [Cilium — Security Policy](https://docs.cilium.io/en/stable/security/policy/): advanced CNI capabilities and observability mechanisms.
- [Calico — Kubernetes NetworkPolicy](https://docs.tigera.io/calico/latest/network-policy/get-started/kubernetes-policy/kubernetes-network-policy): implementing NetworkPolicy with Calico.

**Core takeaway:** Network segmentation between container groups must be grounded in a **trusted flow matrix**, not namespace names or the number of Docker bridges. Apply **default deny**, open only valid business paths, protect both **ingress and egress**, govern labels/permissions, and verify **ALLOW and DENY on the real dataplane**. Combine with vetted images, least privilege, secrets hygiene, application auth, and runtime monitoring to contain lateral movement after a container is compromised.
