# Applying NetworkPolicy, TLS, and Component Access Restrictions

Argo CD maintains connections to Git, manifest/cache data, and permissions to operate across multiple clusters. Therefore, protecting a single HTTPS hostname for the UI is insufficient: you must restrict who can connect directly to `repo-server`, Redis, metrics, and control endpoints, while properly authenticating peers on permitted connections.

This lesson builds a connectivity matrix, applies narrowly scoped `NetworkPolicy` rules, verifies TLS, and restricts access paths into each component. The hands-on portion uses an isolated lab Argo CD; changes to platform network/PKI layers must go through the configuration source that owns them.

## 1. Three control layers with distinct responsibilities

| Layer | Primary question | Example |
| --- | --- | --- |
| NetworkPolicy, firewall, and routing | Which flows can reach which sockets? | Tenant workloads cannot connect directly to Redis |
| TLS and trust | Are connections encrypted and authenticating the right endpoint? | `repo-server` clients verify CA and SAN, not merely enabling TLS |
| Authentication, RBAC, and application policy | What can an identity reaching the API do? | App viewers cannot sync/edit apps out of scope |

Permitting TCP does not grant Argo CD permissions. TLS does not automatically restrict which namespaces/Pods may connect. Argo CD RBAC also does not protect Redis or internal APIs if another process accesses them directly without passing through `argocd-server`.

The practical objective is controlled paths for every workflow: UI/CLI, reconciliation, rendering, login, webhooks, and observability. Both allowed and blocked flows must be tested; "all Pods Ready" does not prove access has been narrowed.

## 2. Diagram flows before writing policies

```mermaid
flowchart LR
    U[Users and CLI] --> G[Managed Gateway or Ingress]
    G --> S[argocd-server]
    S --> R[argocd-repo-server]
    C[application-controller] --> R
    AS[ApplicationSet / Notifications when needed] --> R
    S --> D[Dex or IdP per configuration]
    R --> Git[Permitted Git Helm OCI and dependencies]
    S --> Cache[Redis]
    C --> Cache
    R --> Cache
    C --> K[Target cluster Kubernetes APIs]
    S --> K
    M[Authorized Monitoring] --> Metrics[Per-component metrics]
```

The diagram depicts common flow groups and does not replace an installation inventory. Some systems omit Dex, run HA Redis/proxies, CMP sidecars, ApplicationSet generators calling SCMs, or notifications calling external services. Service meshes, proxies, DNS, and external identities also alter the matrix.

A table to populate from the actual configuration:

| Source | Destination | Common Pod/endpoint port | Functional evidence |
| --- | --- | --- | --- |
| Managed Gateway | `argocd-server` | TCP 8080 on Pod per common manifests | UI and CLI via valid hostname |
| Server/controller and configured clients | `repo-server` | TCP 8081 | Render/refresh from known repository |
| Server, controller, `repo-server` | Single-instance Redis | TCP 6379 | Cache/connectivity supporting normal operation |
| Monitoring | Per-component metrics | e.g., server 8083, repo-server 8084, controller 8082 | Scrapes right targets; tenants are blocked |
| Server | Dex when used | Per actual endpoint, typically 5556/5557 | Login and callback succeed |
| `repo-server` | Git/Helm/OCI/dependencies | Per transport, e.g., HTTPS 443 or SSH 22 | Fetch/render without relying on stale cache |
| Server/controller and needed components | Kubernetes API | Per endpoint, typically 443/6443 | List/watch/reconcile clusters with right permissions |
| Components needing resolution | Actual DNS | UDP and TCP 53 or NodeLocal setup | Resolve permitted services and endpoints |
| Generator/notification/SSO | SCM, webhook, IdP | Per actual provider and proxy | Each enabled integration tested |

Ports are inputs to verify, not a list of ports to open for every Pod. `argocd-server` Service port 443 may forward to `targetPort` 8080; Pod policies must match how the CNI handles that destination. HA Redis/Sentinel, Service names, and Helm chart labels can differ from single-instance manifests.

Consult the [official installation manifest](https://github.com/argoproj/argo-cd/blob/stable/manifests/install.yaml) for your active release, then cross-check live Services/EndpointSlices/Pod labels. Pin the release in platform sources; `stable` URLs change over time.

## 3. NetworkPolicy semantics that easily mislead

### 3.1. Policies are additive allows; there is no deny-wins ordering

Namespaced `NetworkPolicy` selects Pods by selector. Once a direction is isolated, permitted connections are the union of allow rules from all policies selecting the Pod for that direction. Adding a policy "only for the gateway" does not narrow another policy that still has `ingress: - {}`.

For instance, a new policy cannot block a flow opened by an older allow-all policy. To narrow access, edit/remove the broad rule through its owning source, then inspect the effective policy set. Do not delete all policies in a namespace to "start fresh." See [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

`podSelector: {}` in `spec` selects every Pod in the namespace. It does not select cluster-wide. `policyTypes: [Ingress]` does not restrict egress; with ingress-only policies, `repo-server` can still reach outbound targets per existing egress rules or non-isolated state.

### 3.2. Selectors in one peer entry are AND; multiple entries are OR

To allow only one group of Pods in a specific namespace:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: edge-lab
    podSelector:
      matchLabels:
        learning.example.com/role: argocd-gateway
```

`namespaceSelector` and `podSelector` sit inside the same peer item. Splitting them into two `-` items expands the result into two separate source sets.

A `podSelector` peer without `namespaceSelector` selects only Pods in the policy's own namespace. An empty `namespaceSelector` can open access to all namespaces. Controlling who can create Pods, edit labels, or edit namespace labels is part of the trust boundary; a label is not a cryptographic credential of a process.

### 3.3. A CNI must enforce policies and data paths must be tested

API acceptance of a `NetworkPolicy` does not prove dataplane enforcement. Confirm the CNI/install mode supports policies, and test a connection before/after from an unauthorized Pod. If the denied test still gets through, check additive rules, labels, and CNI before declaring success.

If both source and destination are isolated, source egress and destination ingress must both allow the flow. An existing TCP connection does not need two symmetric "reply" rules as separate new connections; however, applications opening callbacks or secondary connections need separate matrix entries.

### 3.4. What standard NetworkPolicy does not provide

| Requirement | What is needed beyond standard NetworkPolicy YAML |
| --- | --- |
| Allow an exact Git FQDN rather than all HTTPS IPs | Egress proxy/firewall or verified CNI FQDN capability |
| Allow URL `/api/webhook` while blocking the rest | Appropriate Gateway/Ingress/L7 policy |
| Identify Argo CD users | Authentication/RBAC and auditing |
| Verify `repo-server` certificates | TLS trust/SAN or mTLS if required by design |
| Block all host/admin/`port-forward` paths | RBAC, node/network isolation, and corresponding platform controls |

NAT, Service implementations, and `hostNetwork` can make observed IPs differ from expected IPs. NodeLocal DNS can use node/link-local IPs rather than CoreDNS Pods. Do not copy an `ipBlock` from one environment and treat it as an accurate ACL for another.

Do not use `kubectl port-forward` access as proof of whether a tenant Pod is blocked or allowed by `NetworkPolicy`: that is an administrative path through the Kubernetes API, distinct from normal Pod-to-Pod networking. `port-forward`/`exec` permissions must be controlled separately.

## 4. TLS hop-by-hop, not only in the browser

### 4.1. Users to Gateway and `argocd-server`

Choose a model and document clearly where TLS terminates:

| Model | Hops protected | What to verify |
| --- | --- | --- |
| TLS passthrough | Client connects via TLS to `argocd-server` through gateway | Server has cert for external hostname; gateway supports needed HTTP/gRPC streams |
| Terminate then re-encrypt to backend | Client–gateway and gateway–server both use TLS | Gateway validates backend CA/SAN properly, not merely HTTPS with verification skipped |
| Terminate then HTTP backend | TLS ends at gateway | Plaintext leg afterward must be accepted in design and properly network-isolated |

Do not treat a `backend-protocol: HTTPS` annotation as proof the gateway verifies the backend certificate. Controller-specific settings vary; follow docs for your platform's supported Gateway/Ingress. Argo CD serves UI and gRPC APIs, so test both CLI and UI; use gRPC-web only when proxies require it and by design. See [Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/).

On the server, `--insecure` disables TLS. In the CLI, an insecure option can mean skipping certificate verification. The same word does not mean the exact same behavior. Do not add an insecure option to silence x509 errors without fixing hostnames/trust/chains.

### 4.2. Endpoint certificates and trust

Certificates need a trusted chain, SANs matching the names clients use, appropriate validity periods, and protected private keys. A public CA certificate is not a private key; a valid trust store does not mean every client gets the server's private key.

`argocd-server` supports certificates via the `argocd-server-tls` Secret; do not edit Argo CD's entire accounts/credentials config Secret just to swap a TLS key pair. Key lifecycle can use cert-manager or the platform's secret mechanism with clear ownership and rotation.

`repo-server` and Dex have their own endpoints/certificates. Enabled TLS might still skip certificate validation on some default internal connections; inspect client configuration. Current docs distinguish explicit CA paths for `repo-server` from older strict-TLS flags. See [TLS configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/tls/) per release.

### 4.3. `repo-server` clients must trust the right CA

On supported versions, `repo-server` clients have CA path flags, such as:

```text
argocd-server / application-controller / applicationset-controller:
  --repo-server-ca-cert-path=/mounted-ca-path/ca.crt

notifications-controller:
  --argocd-repo-server-ca-cert-path=/mounted-ca-path/ca.crt
```

These are client configuration requirements, not generic commands to run on a learner's workstation. The CA file must be mounted in the right container and path; the server certificate must match the SAN of the real service hostname. Check every active client, not only the UI server. Flags/ConfigMap keys vary by version; consult command references for [argocd-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-server/) and [application-controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/server-commands/argocd-application-controller/).

An encrypted TLS setup that skips verification still risks connecting to the wrong server. A narrow network allowlist reduces paths to endpoints, yet does not replace CA/SAN validation.

### 4.4. mTLS does not automatically create internal API RBAC

If `repo-server` must require client certificates, verify your release's mTLS support and configure both the server and all clients. One-way TLS and mTLS are two separate requirements.

mTLS proves a client holds a key issued by a trusted CA; it does not automatically provide fine-grained per-component authorization. Sharing one client certificate also makes multiple clients share the same identity. The [repo-server mTLS](https://argo-cd.readthedocs.io/en/stable/operator-manual/mtls/) doc covers this limitation and certificate/key/CA path settings.

Do not enable mTLS on `repo-server` before preparing all clients/trust and then fix downtime by opening the network or disabling verification. Rotation plans must cover trust overlap, version-appropriate reload/restart timing, and negative tests with cert-less clients.

### 4.5. Redis and outbound connections are independent hops

UI HTTPS does not encrypt Redis traffic. Verify actual Redis transport/auth, including HA/Sentinel/proxies; TLS settings must match on both server and clients. Do not send HTTP commands to Redis to check if "HTTPS works," since Redis is not an HTTP service.

Git HTTPS requires CA and hostname trust; Git SSH requires verified `known_hosts`. Kubernetes API connections need the right CA/serverName/credentials. Do not reuse one external cert across every hop or disable server verification globally for all repos/clusters to work around one broken cert. See [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/) on managing Git trust.

## 5. Restricting access paths into components

### 5.1. Expose only intentional endpoints

Use `ClusterIP` for `repo-server`/Redis/metrics and avoid attaching public LoadBalancers, NodePorts, or public routes to them. For `argocd-server`, restrict access to a managed gateway/VPN/proxy per organizational model. `ClusterIP` is not by itself a firewall; other Pods can reach the Service if policies/routes permit.

Protect metrics and health/profiling/debug endpoints according to need. You can let monitoring scrape metrics without allowing every tenant workload to reach caches/internal APIs. Do not habitually use `namespaceSelector: {}` for metrics when the requirement is monitoring-only.

### 5.2. Webhooks, SSO, and integrations do not mean opening the whole network

Git webhooks need an event-receiving path and configured webhook verification; use appropriate endpoint/gateway rules and secrets. Do not expose the entire UI/API and Redis externally just so webhooks can arrive.

SSO involves browser redirect/callback flows plus back-channel flows from server/Dex to the IdP. A fresh login after tightening egress is stronger evidence than an open UI tab reusing an old session. Active ApplicationSet/notification integrations also need real functional tests.

### 5.3. Security configuration editing belongs to the platform domain

Anyone permitted to edit `NetworkPolicy`/Gateways, namespace labels, certificate Secrets, Deployment sidecars, or Argo CD identities can alter access boundaries. Do not grant those rights to a workload tenant merely because they share Argo CD.

Keep control-plane protection manifests in reviewed platform sources; `AppProject`/cluster RBAC should stop ordinary apps from editing them. Also control `exec`, debug, `port-forward`, Secret reads, and Pod editing. A Pod spoofing an allowed label illustrates why label selectors must rely on namespaces with trustworthy administrative access controls.

## 6. Roll out in narrow scopes with a recovery path

A sound plan before network changes:

1. Inventory versions, components, labels, Services/EndpointSlices, all `NetworkPolicy` objects selecting the Pods, and flows to preserve.
2. Confirm CNI enforcement; prepare positive/negative tests and Kubernetes recovery access independent of the Argo CD UI.
3. Author needed allow rules in target config, review the complete resulting policy set, and identify which broad rules will be edited.
4. Apply each ingress or egress group incrementally, observing functionality with fresh connections and new data/revisions.
5. Handle TLS/trust one hop at a time; do not change certs, routes, CNI, and credentials in a single hard-to-diagnose step.
6. Record results and update owning config sources so another controller does not revert policies/certs.

`NetworkPolicy` is not an atomic transaction across all Pods. When rules change, existing connections can behave differently from new connections depending on the dataplane. Test new connections and all relevant replicas/nodes once policies take effect.

Do not start with namespace-wide default-deny egress in the control plane before knowing DNS, Kubernetes API, IdP, Git/dependencies, and proxies. The lab below isolates only `repo-server` egress with a small defined dependency set; it does not by itself complete egress policies for all components.

## 7. Lab: narrowing ingress and egress of a dedicated Argo CD

### 7.1. Environment prerequisites

The lab assumes the platform has deployed an isolated Argo CD in namespace `argocd-net-lab`, with single-instance Redis and labels matching standard manifests. Do not apply the files below to an Argo CD namespace serving other teams.

| Component | Lab contract |
| --- | --- |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd-net-lab` |
| Gateway Pod | Namespace `edge-lab`, label `learning.example.com/role: argocd-gateway`, no `hostNetwork` |
| Monitoring | Namespace `monitoring-lab`, Pod label `learning.example.com/role: argocd-monitor` |
| Denied-test tenant | Dedicated namespace `tenant-net-lab` |
| DNS | CoreDNS Pods in `kube-system` with label `k8s-app: kube-dns`, UDP/TCP 53 |
| Permitted lab Git | Service `git-lab.git-lab.svc:443`, backend Pod label `app: git-backend` in `git-lab`, target TCP 8443 |
| Denied-egress test endpoint | Service `git-denied.git-lab.svc:443`, different backend label `app: git-denied`, target TCP 8443 |
| UI/CLI hostname | `argocd.lab.example` via managed gateway |

Adjust names/labels/ports for real environments. The DNS contract in the table does not apply automatically to NodeLocal DNS or different CNIs. Both test Git endpoints must actually be reachable from the `repo-server` network namespace before tightening egress; an already-broken endpoint cannot serve as a meaningful negative test.

`repo-server` in the lab needs only DNS, Redis, and lab Git. The repository has no Helm dependencies, Kustomize remote bases, Git submodules/LFS, OCI sources, CMPs accessing KMS, or other tracing endpoints. If present, add each required flow after review; do not open all HTTPS just to keep an uninventoried demo working.

The platform has prepared TLS/trust for Git, gateway, and Argo CD; learners have administrative Kubernetes recovery access, pinned baseline sources, and permission to edit lab-only policies. External namespaces already have suitable source egress/destination ingress for the tested flows. Do not guess-edit their shared policies.

### 7.2. Scoped inventory inspection

```powershell
kubectl --context gitops-lab -n argocd-net-lab get pods --show-labels
kubectl --context gitops-lab -n argocd-net-lab get services -o wide
kubectl --context gitops-lab -n argocd-net-lab get endpointslices
kubectl --context gitops-lab -n argocd-net-lab get networkpolicies
kubectl --context gitops-lab -n argocd-net-lab get networkpolicies -o yaml
kubectl --context gitops-lab -n edge-lab get pods --show-labels
kubectl --context gitops-lab -n monitoring-lab get pods --show-labels
kubectl --context gitops-lab -n kube-system get pods -l k8s-app=kube-dns --show-labels
```

This reads network configuration without outputting Secrets. Record which policies select server/`repo-server`/Redis, who manages them, and which broad rules will be replaced. If a namespace-wide ingress/egress allow policy remains, handle it in target config or note explicitly that the lab cannot verify narrowing yet.

Specifically, upstream manifests in some releases have broad server ingress and multi-namespace metrics rules. This lesson uses the common upstream policy names below to illustrate **replacing the config of owned objects in the lab**, rather than adding a new name and assuming the old rule stops applying. If your installation uses different names, patch the owning sources instead of creating overlapping policy sets.

## 8. Target lab policies

Save the following files in the lab's platform overlay and review the full rendered policy set. They replace only three ingress policies and add one egress policy for `repo-server`; other components retain platform-vetted policies.

### 8.1. Server accepts traffic only from gateway and monitoring

`network/server-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-server-network-policy
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-server
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-lab
          podSelector:
            matchLabels:
              learning.example.com/role: argocd-gateway
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring-lab
          podSelector:
            matchLabels:
              learning.example.com/role: argocd-monitor
      ports:
        - protocol: TCP
          port: 8083
```

The first rule selects gateway Pods specifically in `edge-lab`, not Pods with that label in any namespace. The separate metrics rule prevents monitoring from calling UI/API on 8080. If a real gateway uses `hostNetwork` or source NAT that strips Pod identity, this YAML does not match the contract; verify the dataplane and design appropriate peers before applying.

Kubelet health probes have distinct networking behavior; verify readiness/liveness in your installation after changes. Do not open 8080 to all sources merely because a probe needs CNI-specific adjustment.

### 8.2. `repo-server` accepts only listed internal clients

`network/repo-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-repo-server-network-policy
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-repo-server
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchExpressions:
              - key: app.kubernetes.io/name
                operator: In
                values:
                  - argocd-server
                  - argocd-application-controller
                  - argocd-applicationset-controller
                  - argocd-notifications-controller
      ports:
        - protocol: TCP
          port: 8081
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring-lab
          podSelector:
            matchLabels:
              learning.example.com/role: argocd-monitor
      ports:
        - protocol: TCP
          port: 8084
```

Peer clients here select only Pods in the policy's own namespace. The component list reflects the lab's client flows; remove unused components or add actually needed clients per your configuration/release. Do not open entire application namespaces just to fix a missing generator/CMP connection.

### 8.3. Redis accepts nothing from tenant workloads

`network/redis-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-redis-network-policy
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-redis
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchExpressions:
              - key: app.kubernetes.io/name
                operator: In
                values:
                  - argocd-server
                  - argocd-repo-server
                  - argocd-application-controller
      ports:
        - protocol: TCP
          port: 6379
```

This matches the single-instance Redis contract. Do not apply this as-is to HA Redis while omitting proxies/Sentinel/health/metrics or other client destinations. The policy restricts only the network; Redis auth/TLS still must be configured and verified separately.

### 8.4. `repo-server` reaches only DNS, Redis, and lab Git

`network/repo-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-repo-server-egress
  namespace: argocd-net-lab
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-repo-server
  policyTypes:
    - Egress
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
    - to:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: argocd-redis
      ports:
        - protocol: TCP
          port: 6379
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: git-lab
          podSelector:
            matchLabels:
              app: git-backend
      ports:
        - protocol: TCP
          port: 8443
```

The Git Service listens on 443, while the backend contract uses target port 8443. Verify how your CNI handles Service translation; tests must traverse the same hostname/service path `repo-server` will use. Do not substitute a temporary Pod IP to get a brittle passing test.

This policy does not create an FQDN allowlist. It permits backend Pods matching the selector in namespace `git-lab` on that port; who can edit labels/deploy backends is part of the trust boundary. For external Git, use a supported egress proxy/CNI FQDN/firewall, check redirects/CDNs/dependencies and TLS trust, and do not guess-translate hostnames into static `ipBlock` rules.

## 9. Controlled apply and checking effective configuration

Prepare a recoverable overlay/baseline beforehand. If Git/a controller owns these policies, update at that source and sync per process; do not run manual applies simultaneously while Git reverts to older versions.

For a lab seeded by a single administrator, each file can be schema-checked and applied in stages:

```powershell
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/server-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/repo-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/redis-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply --dry-run=server -f network/repo-egress.yaml
```

Dry-run does not execute the dataplane or prove the CNI blocks traffic. Review diffs against the owning source; once verified, apply group-by-group and check after each step:

```powershell
kubectl --context gitops-lab -n argocd-net-lab apply -f network/server-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply -f network/repo-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply -f network/redis-ingress.yaml
kubectl --context gitops-lab -n argocd-net-lab apply -f network/repo-egress.yaml
```

Commands are separated so operators can stop at whichever step causes unintended behavior. After each group, inspect the objects and any other policies selecting the same Pods:

```powershell
kubectl --context gitops-lab -n argocd-net-lab describe networkpolicy argocd-server-network-policy
kubectl --context gitops-lab -n argocd-net-lab describe networkpolicy argocd-repo-server-network-policy
kubectl --context gitops-lab -n argocd-net-lab describe networkpolicy lab-repo-server-egress
kubectl --context gitops-lab -n argocd-net-lab get pods
```

If another broad policy remains active, negative tests may still connect. Report accurately that access is not yet narrowed rather than piling on differently named deny policies.

## 10. Positive/negative network testing

### 10.1. Separately prepared image and probe sources

Use a platform-approved diagnostic image, e.g. `registry.example.com/lab/netcheck:1.0.0`, providing `curl`, `nc`, `getent`, and `/bin/sh`, runnable as non-root. Substitute a real image with matching tools/syntax.

Prepare two admin-created probe Pods: one in `edge-lab` and one in `tenant-net-lab`. Only the `edge-lab` Pod gets the gateway label used in the rule; do not reuse real Argo CD component labels on dummy Pods, or Services may mistakenly route traffic to them.

Example permitted probe, with ConfigMap `lab-public-ca` holding the public CA to verify the server already created in `edge-lab`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gateway-netcheck
  namespace: edge-lab
  labels:
    learning.example.com/role: argocd-gateway
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: netcheck
      image: registry.example.com/lab/netcheck:1.0.0
      command: [/bin/sh, -c, 'sleep 1800']
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: [ALL]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
      volumeMounts:
        - name: trust
          mountPath: /trust
          readOnly: true
  volumes:
    - name: trust
      configMap:
        name: lab-public-ca
```

The probe is not a real gateway, only an admin-created test source matching the lab label. Permission to create Pods with this label in `edge-lab` must be restricted. Do not let tenants self-apply labels to simulate a production privilege boundary.

Create a second probe named `tenant-netcheck` in namespace `tenant-net-lab`, with a matching public CA ConfigMap in that namespace. You may place the same gateway label on the tenant Pod to prove `namespaceSelector` is also enforced. Do not create/modify shared namespaces just to make tests pass easily.

### 10.2. Server connectivity from an authorized source

With a server certificate having a SAN for `argocd-server.argocd-net-lab.svc`, test a new connection:

```powershell
kubectl --context gitops-lab -n edge-lab exec gateway-netcheck -- curl --cacert /trust/ca.crt --connect-timeout 3 --max-time 8 --silent --show-error --output /dev/null --write-out '%{http_code}' https://argocd-server.argocd-net-lab.svc/healthz
```

Expect TLS verification to succeed and `/healthz` to respond per lab baseline. Do not pass `-k` to turn a CA/SAN failure into a "network pass." You may run a separate TCP probe if separating L4 from TLS, provided reports state clearly which layer was tested.

From `tenant-net-lab`, the same destination must fail to connect when the rule is active:

```powershell
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- getent hosts argocd-server.argocd-net-lab.svc
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- curl --cacert /trust/ca.crt --connect-timeout 3 --max-time 8 --silent --show-error --output /dev/null https://argocd-server.argocd-net-lab.svc/healthz
```

Expect DNS to resolve while the connection is blocked. If DNS fails to resolve, you do not yet have proof the ingress policy blocked it. Receiving HTTP 401/403 or an x509 error from the target means traffic reached the application/TLS layer; that is not the "cannot reach socket" result `NetworkPolicy` must prove.

### 10.3. Tenants cannot directly reach `repo-server`/Redis

```powershell
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- nc -z -w 3 argocd-repo-server.argocd-net-lab.svc 8081
kubectl --context gitops-lab -n tenant-net-lab exec tenant-netcheck -- nc -z -w 3 argocd-redis.argocd-net-lab.svc 6379
```

Expect new connections to fail while Services/backends remain Ready. Do not send credentials or cache-read commands to test blocking Redis. Check that the probe's own source egress does not block everything; otherwise you cannot distinguish destination ingress from source policy.

Exit codes/messages vary across `nc` implementations. Record source Pod/namespace/node, destination, timestamp, before/after results, and policy revision; where needed, use platform-provided flow logs/CNI verdicts to confirm drop points.

### 10.4. `repo-server` egress uses the exact network namespace

To prove `repo-server` policy, probes must use the `repo-server` Pod's network. Creating a diagnostic Pod with a different label will not match the same selectors and proves nothing about renderer egress.

Lab administrators can use a privilege-restricted ephemeral debug container inside the exact Pod if the platform permits; see [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/). It shares the Pod network and is subject to Pod policies without spoofing component labels on a new Pod.

Example after selecting an exact lab `repo-server` Pod, using a diagnostic image compatible with the `restricted` profile:

```powershell
$repoPod = '<CONFIRMED_LAB_REPO_SERVER_POD_NAME>'
if ($repoPod.Contains('<')) { throw 'Select the actual lab repo-server Pod first' }
kubectl --context gitops-lab -n argocd-net-lab debug "pod/$repoPod" --container=netcheck --image=registry.example.com/lab/netcheck:1.0.0 --profile=restricted --attach=false -- /bin/sh -c 'sleep 600'
```

Do not use privileged/sysadmin profiles or mount private keys for probes. If ephemeral containers are disallowed, use platform-provided dataplane observation tools; do not grant broad debug permissions just to finish the lab.

Run before and after tightening egress while the container is running:

```powershell
kubectl --context gitops-lab -n argocd-net-lab exec $repoPod -c netcheck -- getent hosts git-lab.git-lab.svc
kubectl --context gitops-lab -n argocd-net-lab exec $repoPod -c netcheck -- nc -z -w 3 git-lab.git-lab.svc 443
kubectl --context gitops-lab -n argocd-net-lab exec $repoPod -c netcheck -- nc -z -w 3 git-denied.git-lab.svc 443
```

After policy enforcement, permitted Git remains reachable while `git-denied` is unreachable. Both must have worked at the prior baseline with Git-side ingress unchanged during the test. This is an L4 check and does not replace TLS/Git auth or business rendering.

The debug container exits when `sleep` finishes, though the ephemeral container record can remain in the Pod spec until the Pod is replaced. Do not delete Pods or roll out components solely to hide diagnostic records without an operational reason.

### 10.5. Rendering must fetch fresh data from permitted sources

Prepare a dedicated lab Application named `net-policy-demo` in the lab Argo CD, reading `main`/demo path from the permitted Git repo and deploying only a harmless ConfigMap into an assigned lab workload namespace. Baseline manifest in the repo:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: net-policy-demo
data:
  marker: policy-test-v1
```

Application/Project must restrict exact repository/path/destination and kind `ConfigMap`, per lab app-creation procedures. Do not use a production app as a render test. Before tightening networking, verify baseline sync/health and record the Git SHA.

After policies apply, make a valid new commit changing only the marker to `policy-test-v2`, record the SHA accepted on `main`, and refresh through the authenticated endpoint:

```powershell
argocd app get net-policy-demo --refresh --argocd-context net-lab
argocd app manifests net-policy-demo --argocd-context net-lab
```

Verify the new revision and `v2` marker. The same app remaining `Healthy` from cached `v1` does not prove `repo-server` can reach Git. If hard refresh is needed in the lab to force regeneration, use it deliberately on one app; do not mass-hard-refresh the control plane.

Once the diff is right, sync the lab app per granted permissions and confirm the live ConfigMap. Also test a fresh login/CLI via the gateway, check monitoring metrics, and run negative metrics tests from the tenant. Tests must cover all remaining enabled flows in the matrix, not just one socket.

## 11. Applying and verifying TLS in the lab

### 11.1. Prepare certificates matching final endpoints

The lab uses either TLS passthrough to the server or re-encrypted TLS from the gateway with backend verification. In both cases, the server keeps TLS enabled. If a real design uses HTTP behind the gateway, document that plaintext hop and compensating controls separately; do not use that config for the direct TLS test in section 10.

The platform issues a lab key/cert pair with SANs including the external hostname `argocd.lab.example` and service hostname `argocd-server.argocd-net-lab.svc` used in probes. Names must match real targets; never treat Common Name as a substitute for SAN. The public CA for clients/probes is the trust anchor for this certificate pair.

On the lab admin machine, inspect only public certificate info without printing private keys:

```powershell
openssl x509 -in C:/lab-pki/argocd-server-chain.pem -noout -subject -issuer -dates -ext subjectAltName
```

The chain file must contain leaf and intermediates as required by server/clients. Verify key pair/algorithm/usage via the PKI process; do not test with a shared private key from outside lab scope.

If Secret `argocd-server-tls` does not yet exist and the lab uses manual bootstrap rather than a certificate controller, an admin can create it directly from protected files:

```powershell
kubectl --context gitops-lab -n argocd-net-lab get secret argocd-server-tls
kubectl --context gitops-lab -n argocd-net-lab create secret tls argocd-server-tls --cert=C:/lab-pki/argocd-server-chain.pem --key=C:/lab-pki/argocd-server-key.pem
```

Run `create` only after confirming the Secret does not exist and administrative procedures allow this seed method. If managed by cert-manager/secret controller/Git, update via the existing owner; do not delete and recreate. Do not commit keys, dump Secrets, or generate manifests containing keys in the repo for convenience.

In server config sources, keep TLS enabled. Example configuration field to merge into the existing ConfigMap for supported releases:

```yaml
data:
  server.insecure: "false"
```

This is a config fragment, not an entire ConfigMap overwriting all other keys. If changing env/startup parameters, roll out the proper workload per lab runbook. Distinguish certificate swaps the server can reload from startup option changes requiring process restarts.

### 11.2. Verifying external endpoints without skipping verification

From an authorized user network going through the gateway:

```powershell
curl.exe --cacert C:/lab-pki/lab-root-ca.pem --connect-timeout 3 --max-time 10 --silent --show-error --output NUL --write-out '%{http_code}' https://argocd.lab.example/healthz
```

This is a Windows PowerShell example using `curl.exe`; adjust the output sink for other environments. Do not pass `-k`, and do not send login tokens before verifying trust/hostname. With passthrough, the external cert must be the server's; with terminate/re-encrypt, the external cert is the gateway's and the backend must be verified separately.

OpenSSL can explicitly verify handshake, SNI, and hostname:

```powershell
'' | openssl s_client -connect argocd.lab.example:443 -servername argocd.lab.example -CAfile C:/lab-pki/lab-root-ca.pem -verify_hostname argocd.lab.example -verify_return_error -brief
```

`-servername` sends SNI, and `verify_hostname` checks the target name; seeing a certificate returned does not prove verification passed. Check exit/result per your OpenSSL version. Consult [openssl s_client](https://docs.openssl.org/master/man1/openssl-s_client/) and [openssl x509](https://docs.openssl.org/master/man1/openssl-x509/).

Then log in with a CA-trusting client per configured auth without saving a lab context with skip-verify flags. Test a fresh UI load, API/CLI app reads, and fresh SSO if enabled. A `200` on `/healthz` does not prove gRPC routing or OIDC callbacks work.

TLS negative tests must be separate from network negative tests: from an authorized source, a mismatched CA or hostname absent from SAN must fail verification. Test only against lab endpoints and send no credentials. Do not create extra public routes or alter shared DNS just to produce negative tests.

### 11.3. Configuring internal `repo-server` trust per supported release

To test inter-component TLS, provision a dedicated certificate for `repo-server` with a SAN matching its internal service hostname and place it in the designated Secret per runbook. Do not merge it with the user-facing endpoint's private key.

One explicit CA-path approach mounts a public CA bundle at the same path across all clients. The Pod template fragment below must be merged into each client Deployment/StatefulSet in platform sources, not applied as a standalone Deployment:

```yaml
spec:
  template:
    spec:
      containers:
        - name: ACTUAL_CLIENT_CONTAINER_NAME
          volumeMounts:
            - name: repo-server-trust
              mountPath: /app/config/lab-repo-trust
              readOnly: true
      volumes:
        - name: repo-server-trust
          configMap:
            name: lab-repo-server-ca
```

ConfigMap `lab-repo-server-ca` holds key `ca.crt` with the verified public CA bundle. Substitute actual container names and add the fragment to the connecting server/controller/ApplicationSet/notifications components; do not accidentally replace entire `containers`/`volumes` lists with one item.

On releases with current keys, the matching client config fragment may look like:

```yaml
data:
  server.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
  controller.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
  applicationsetcontroller.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
  notificationscontroller.repo.server.ca.cert.path: /app/config/lab-repo-trust/ca.crt
```

Verify against your installation and set keys only for active components. Do not simultaneously leave plaintext mode enabled on clients or disable TLS on `repo-server` and expect CA paths to take effect. The CA file must exist inside containers when clients start; inspect rendered mounts/config without dumping Secrets.

Plan `repo-server` certificate rotation and roll out processes needing reloads per release docs, then test rendering a new revision, all clients, and negative handshakes from authorized sources. During CA transitions, overlapping trust bundles may be needed; revoke old trust only after proving all endpoints/clients use the new chain.

If using mTLS, add the client CA on `repo-server`, client certs/keys on each client, and verify clients lacking certs are rejected. Do not infer client authentication from server CA paths. If using a service mesh, evaluate both sidecar TLS and paths bypassing sidecars; `NetworkPolicy` YAML alone does not prove all traffic traverses the mesh.

### 11.4. TLS rotation and monitoring

Monitor certificate expiry/issuance and handshake errors before they cause outages. Test reconnections after rotation; stale sessions can mask clients failing new auth.

Determine per change whether hot reload or a rollout is needed per release. Docs distinguish the user-facing server from `repo-server`/Dex; do not apply one reload rule to all components. Maintain capacity/HA windows and watch controller/repository operations during changes.

Do not paste private keys into logs, incident tickets, or Git diffs to prove certificates rotated. Use issuer/serial/fingerprint, SANs, expiry, and fresh handshake results as proper evidence; still consider environment disclosure levels for public cert metadata.

## 12. Verifying permissions and administrative bypass paths

Once policies/TLS are working, review adjacent administrative boundaries:

| Permission/access path | Why it must be restricted |
| --- | --- |
| Creating Pods/editing labels in allowed namespaces | Can create traffic sources matching selectors |
| Editing NetworkPolicies or Gateway routes | Can reopen blocked flows |
| Reading certificate Secrets/client keys | Can impersonate TLS identities or replay connections |
| `exec`/debug into allowed Pods | Uses that Pod's network and capabilities for internal access |
| `port-forward` to components | Administrative path outside Pod-to-Pod checks |
| Editing Deployment/CMP images/commands | Can change executed code within privileged/secret domain |
| Node/CNI permissions or cluster-admin | Can modify or bypass multiple control layers |

`NetworkPolicy` is not a barrier against someone administering nodes/CNI. Choose appropriate administrative domains and cluster/namespace separation. When teams with different trust levels share Argo CD, evaluate separate instances/renderers, Git permissions, and credentials rather than just adding a shared policy.

Evaluate permissions via managed RBAC/identity sources. Do not attempt privilege escalation or read real secrets to prove an exploit is possible. For tenant tests, use a lab identity with defined permissions and record allow/deny outcomes without tokens.

## 13. Troubleshoot in order: DNS, L4, TLS, then application

| Symptom | Check first | Interpretation |
| --- | --- | --- |
| Hostname fails to resolve | DNS egress, CoreDNS/NodeLocal, search domains | Has not reached TCP/TLS yet |
| DNS works yet connect times out | CNI rules on both ends, NAT/Service endpoints, routes/firewalls | Possibly network-blocked; need source/dest evidence and baseline |
| Connection refused | Endpoint/listener/port/readiness and dataplane | Do not automatically assume `NetworkPolicy` denied it |
| x509 unknown authority | CA bundle/chain and client mount/path | Network reached TLS; fix trust on the right hop |
| Hostname/SAN mismatch or expired | Certificate actually served by target endpoint | Adding a CA cannot fix a wrong name or expired cert |
| TLS passes yet HTTP 401/403 | Authentication, RBAC, session/CSRF at endpoint | Do not open `NetworkPolicy` to fix an application decision |
| UI passes, CLI gRPC fails | Gateway HTTP/2/gRPC or gRPC-web/path | Check matching route/protocol |
| Old login works, fresh login fails | SSO back-channel/redirect/callback and IdP egress | Cached sessions can hide blocked dependencies |
| App still Healthy yet fresh revision fails | `repo-server` to Git/dependencies or TLS/cache | Check new commit rather than trusting stale status |
| Tenant still reaches Redis/repo | Other broad allow policies, selectors, or unenforced CNI | Inspect policy union; do not add a named deny rule |
| Only one replica/node fails | Labels, policy propagation, CA/config rollout, node CNI | Test new connections across each affected path |
| Metrics vanish after tightening network | Monitoring Pod/source egress and metrics ports | Allow the right source/port rather than opening all ingress |

Do not jump to `curl -k`, opening `0.0.0.0/0` on all ports, disabling all policies, or granting `cluster-admin` as a first troubleshooting step. Keep experiments small so you know which layer changed the outcome.

If lab rollback is needed, restore known-good policy/config via administrative Kubernetes access and owning sources. Do not depend on a blocked UI to fix the rule blocking it. Do not bulk-delete NetworkPolicies/certificate Secrets; that can open unintended access or break other endpoints.

## 14. Completion evidence and long-term operations

Complete the lesson when you have a connectivity matrix tied to real components/versions, a list of owning config sources, and two-sided verification:

- UI/CLI/fresh login traverse the gateway via the right routes and validate TLS without skipping verification.
- Tenants cannot directly reach `repo-server`/Redis/metrics outside permitted scope, with controlled DNS and probe sources.
- `repo-server` still fetches/renders fresh revisions from permitted sources yet cannot connect to the lab endpoint excluded from the egress allowlist.
- Monitoring and active integrations still function; any untested flows are noted explicitly.
- Internal clients validate `repo-server` per trust design; mTLS/Redis TLS are claimed enabled only when those exact hops have corresponding configuration and evidence.
- Rotation/recovery procedures exist and required admin privileges are scoped/audited.

Record policy revisions, labels/namespaces/source Pods/nodes, hostnames/ports, public certificate metadata, and test timestamps. Do not collect credentials or full secret manifests as network evidence.

A system applying only the lab's three ingress policies cannot be described as having isolated all Argo CD egress. External HTTPS also does not prove Redis uses TLS. Reports must state accurately which hops were verified and what still depends on platform design.

When upgrading Argo CD/charts/CNI or adding ApplicationSet generators, CMPs, OCI sources, or new IdPs, update the matrix and re-run relevant checks. Manifest diffs are not only image versions: changed default labels/ports/Services/NetworkPolicies and TLS options can also shift network boundaries.

## 15. Cleaning up the lab with clear ownership

Identify which probe Pods, demo apps, workload ConfigMaps, policy overlays, and PKI identities belong exclusively to the lab. Remove probes by confirmed names; do not delete real gateway/monitoring infrastructure just because they live in a namespace used during testing.

If keeping the lab Argo CD, retain reviewed protective configs or restore an accepted baseline via owning sources. Deleting the single egress policy can return `repo-server` to an un-isolated state; deleting a policy does not mean the system "keeps the same protection."

If tearing down the whole instance, plan cleanup of Applications/workloads per finalizers/cascade, routes, certificates/identities, and dedicated namespaces. Do not delete CRDs, shared CNI policies, gateway controllers, root CAs, or certificates/private keys belonging to other environments. Revoke lab permissions/credentials via their issuing systems, not just by deleting local files.