# Isolating mTLS, Workload Identity, and Certificate Failures

A Kubernetes API suddenly returns `503` across the service mesh after the platform team switches a namespace to strict mTLS. Pods remain `Running` and `Ready`, DNS returns the right ClusterIP, TCP to the service port succeeds, yet the client proxy logs an upstream connection failure. One group concludes "the certificate expired", while another wants to disable mTLS to restore service. Neither conclusion has **enough evidence**: mTLS can fail because the sender is not using TLS, the certificate has the wrong trust domain or expired, an authorization policy blocks it, the path bypasses proxies, config distribution failed, or the application/endpoint is completely unrelated to TLS.

This lesson belongs to the **Service mesh** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice the workflow from **symptoms → impact scope → DNS/IP/routing/TCP → mTLS/certificates/workload identity → authorization policy → HTTP/gRPC and backend**, using packet captures, proxy logs, control-plane status, and concurrent metrics to **isolate root causes instead of modifying configs by guesswork**.

> **Illustrative Scope:** Namespaces `shop`, `ops`, Service `orders.shop.svc.cluster.local`, Pods/service accounts, and addresses `192.0.2.10`, `198.51.100.20`, `10.244.2.17` are examples only. Syntax and paths for Istio, Linkerd, Envoy, SPIFFE/SPIRE, and cert-manager depend on version, mode, and permissions. All observational `kubectl`/`istioctl`/`linkerd` commands must run only on authorized clusters. **Do not print/export private keys or Secret contents into tickets, do not disable mTLS, delete policies, edit trust bundles, mass-restart proxies, spin up debug Pods, or capture production payloads without approval.**

## 1. Learning Outcomes

After this lesson, you can:

1. Draw the exact **client app → outbound proxy/ztunnel → network → inbound proxy/ztunnel/waypoint → server app** path, marking which segments use mTLS, which may be plaintext, and where mesh bypass occurs.
2. Distinguish **one-way TLS**, **mutual TLS (mTLS)**, **workload identity**, **SPIFFE ID**, **trust domain**, **CA/trust anchor**, **certificate chain**, **SAN**, **SNI**, and authorization policies.
3. Read X.509 certificates at the level needed for mTLS: `subjectAltName`, validity `notBefore/notAfter`, issuer, signing chain, key usage/EKU, and identity mapping, without confusing DNS SAN with URI SAN.
4. Separate **missing listener/route, TCP reset/timeout, TLS alert, peer verification failure, RBAC denied, HTTP 404/503/504** by hop.
5. Inspect **PeerAuthentication, DestinationRule, AuthorizationPolicy** in Istio and cross-check Envoy listener/cluster/secret state with read-only tools.
6. Recognize impacts of **SDS/certificate rotation, clock skew, CA rollover, unsynced trust bundles, workload service account changes, and trust-domain migrations**.
7. Compare **Istio sidecar, Istio ambient, and Linkerd** models to avoid looking at the wrong proxy or forcing one implementation's assumptions onto all meshes.
8. Design checks **from the exact failing source, matching service/port/SNI, in both request/response directions**, using a healthy source control, original Pod, and gateway.
9. Write a technical conclusion with **evidence, observation limits, owned changes, and post-change security verification**.

## 2. Start from the Real Path: Where Does mTLS Live?

### 2.1. A Service Mesh Does Not Put TLS on Every Hop

In a typical **sidecar proxy** model, the app sends requests to the normal service name. Traffic can be intercepted into the source Pod's outbound proxy, which performs mTLS to the destination Pod's inbound proxy; the inbound proxy then forwards the request to the app on localhost/PodIP per config. The result is **mTLS between proxies**, not necessarily TLS from application code to application code.

```text
Client Pod                                               Server Pod
+-------------------+                          +---------------------+
| client app        |                          | server app          |
| HTTP/gRPC client  |                          | HTTP :8080          |
|       |           |                          |        ^            |
|       v           |                          |        |            |
| outbound sidecar  | -- mTLS over network --> | inbound sidecar     |
+-------------------+                          +---------------------+
          ^                                             ^
     policy/route                                  cert/identity
     clusters/EDS                                  authn + RBAC
          \______________ mesh control plane __________/
               service discovery + config + SDS
```

**Never infer "the app uses HTTPS" means "mesh mTLS is running".** An app may speak HTTPS to a gateway while proxy–proxy traffic lacks mesh mTLS; or the app may send internal HTTP while proxies use full mTLS. An uninjected Pod or excluded port may take a **path outside the mesh**.

### 2.2. Four Easily Confused Paths in the Same System

| Path | Possible encryption/authentication | What to observe |
|---|---|---|
| Client app → outbound proxy in same Pod | Usually plaintext or original protocol, depending on interception | Redirect/routing, listener, local app socket |
| Outbound proxy → inbound proxy | Mesh mTLS when workloads and policies align | Client identity, server identity, trust bundle, TLS handshake |
| Inbound proxy → server app in same Pod | May be plaintext or app TLS; distinct from mesh mTLS | Destination socket, app logs, readiness |
| External browser → ingress gateway → mesh workload | External TLS terminates/passes through at gateway; gateway→backend hop may use mesh mTLS | Gateway SNI/cert, route, gateway workload identity |

In **Istio ambient**, a flow may traverse **ztunnel** and (if L7 processing applies) a **waypoint**, instead of Envoy sidecars inside each Pod. Locate the right L4/L7 path in that mode. In **Linkerd**, proxies, identity services, and policy models differ from Istio; the same word "mTLS" does not mean the same CRDs/admin ports.

### 2.3. First Symptoms Must Be Tied to an Observation Point

Writing "Pod `checkout` in namespace `shop` called `orders.shop.svc.cluster.local:8080` at 10:32:14+07, received HTTP 503 from outbound proxy, request ID X; client `billing` calling the same endpoint still gets 200" helps far more than "mesh is broken". Identify which proxy **emitted 503**, whether it attempted upstream, whether TCP/TLS succeeded, and whether the backend received the request.

## 3. One-Way TLS and Mutual TLS: Who Proves What?

### 3.1. One-Way TLS

In standard server-authenticated TLS, the **server presents a certificate chain**, and the client checks the CA chain, validity period, and expected server name (DNS/IP SAN or app-specific identity). The client may have no certificate of its own. This is standard TLS between browsers and HTTPS sites.

### 3.2. mTLS Requires Mutual Peer Authentication

With mTLS, the **client also presents a certificate or performs the designed peer authentication mechanism** so the server verifies the client identity; in a mesh, identity is usually tied to a workload/service account rather than an end-user login.

```text
Client proxy                              Server proxy
   | ------ TLS ClientHello ------------> |
   | <----- ServerHello + certificate ----|
   | (verify trusted server identity)     |
   | <----- CertificateRequest (mTLS) ----|
   | ------ client certificate ----------> |
   | (server verifies client identity)    |
   | ===== authenticated secure channel ==|
   | ---------- HTTP/gRPC bytes --------> |
```

This diagram is logical only, **not the exact message order of every TLS 1.2/1.3 handshake**. In TLS 1.3, many handshake messages after ServerHello are encrypted; passive packet captures cannot read all certificates/alerts in every case. Successful mTLS confirms **both sides verified matching technical identities**, not that the request is authorized for business operations.

### 3.3. Authentication Differs from Authorization

- **Authentication:** did the peer prove a valid identity under the trust policy?
- **Authorization:** is that identity permitted to call this path/port/method/service?
- **Application identity:** which user/session/HTTP JWT/business role is calling? This may be completely separate from the Kubernetes service account.

For example, mTLS succeeds and the proxy verifies the client SPIFFE ID as `spiffe://cluster.local/ns/shop/sa/checkout`, yet `AuthorizationPolicy` only permits service account `payments` to call `POST /charge`. The result can be **403/RBAC denied even with completely valid certificates**. Rotating the CA or renewing certs will not fix that authorization denial.

## 4. SPIFFE Workload Identity: Do Not Use IP Addresses as Identity

### 4.1. Workload Identity URI

An example SPIFFE ID:

```text
spiffe://cluster.local/ns/shop/sa/checkout

|<--- trust domain --->| namespace   service account
     cluster.local          shop        checkout
```

This is a **logical identifier**, not a browser URL and not a Pod DNS address. In many Kubernetes meshes, identity is bound to namespace/service account; changing a Deployment's `serviceAccountName` from `checkout` to `default` can change the **mTLS peer identity** even when hostname, Pod IP, and Service remain unchanged. Exact identity binding is handled by the CA/agent/control plane; **never assume every mesh uses trust domain `cluster.local`**.

### 4.2. Trust Domain and Trust Bundle Are Two Different Things

- **Trust domain** is the naming boundary of SPIFFE identities (`spiffe://prod.example/ns/...`).
- **Trust bundle/trust anchors** hold the public CA certificates accepted to validate certificate chains. Two clusters sharing a trust domain string yet holding different trust anchors may fail to authenticate each other.
- **Federation/trust-domain aliases** can allow authenticating identities from another domain as configured; do not automatically assume every foreign identity is valid or all aliases are equivalent.
- **CA issuer** issues workload certs; a cert signed by a CA not trusted by the peer will fail even if the SAN text looks right.

### 4.3. Reading Identity from URI SAN

An X.509-SVID can carry a SPIFFE ID in its **URI Subject Alternative Name (URI SAN)**. Example:

```text
X509v3 Subject Alternative Name:
    URI:spiffe://cluster.local/ns/shop/sa/checkout
Validity:
    Not Before: <timestamp>
    Not After : <timestamp>
Issuer:
    <workload CA / intermediate>
```

Do not look at `CN=checkout` and conclude the identity is right. Meshes typically use URI SANs and identity policies, whereas HTTPS browsers use DNS SANs to check hostnames. **CN/subject strings do not replace SAN policy**; mTLS trust-domain and exact principal matching must be checked against the actual identities the proxy uses.

### 4.4. Workload Identity Does Not Prove the Pod Is Authorized

In a mesh, a workload certificate may be valid while an AuthZ policy blocks its identity; or multiple Pods sharing a service account share the same identity across replicas. An authentication log showing "SPIFFE valid" does not identify which end user is using the app. For authorization analysis, combine **source workload identity + request method/path/port + namespace + destination policy + user-level auth** per design.

## 5. X.509 Fields to Inspect When Suspecting Certificate Errors

| Component | Diagnostic question | Pitfall |
|---|---|---|
| `notBefore` | Is the cert valid yet according to the peer's clock? | Clock skew/wrong node time causes "not yet valid" |
| `notAfter` | Has the cert expired? | Cert valid yet trust root expired or was replaced |
| `Issuer`/chain | Does the signature/CA chain reach an accepted trust anchor? | Missing intermediate in chain, unsynced bundle |
| `URI SAN` | Does the SPIFFE ID match expected trust domain/ns/SA? | Pod owner changed SA, trust domain migration |
| `DNS/IP SAN` | When using DNS/server-name TLS, does SAN match the name? | Mesh SPIFFE checks and HTTPS hostname checks follow different rules |
| `Key Usage`, `Extended Key Usage` | Is the cert suitable for client/server auth per stack/policy? | Right CA yet wrong EKU purpose |
| Key pair | Does the proxy's private key match the cert? | Key load failure, SDS sync error; never dump keys |
| Serial/fingerprint | Distinguishes old/new cert versions across proxies? | Do not rely on fingerprint alone to judge validity |
| Chain depth/algorithms | Does the TLS implementation support the chain, sig alg, cipher/protocol? | Do not confuse version/cipher errors with identity ACLs |
| Revocation (if applicable) | Does the mesh/PKI use revocation? | Do not assume all mesh workloads use OCSP/CRL |

Certificate rotation does not rotate the root CA every time: it may rotate **leaf**, **intermediate**, or **root/trust bundle** with very different blast radii. Seeing a cert "valid until tomorrow" still requires checking **the cert actively served/fetched via SDS by the exact proxy**, not just a secret sitting in the control plane.

## 6. Classifying TLS Failures by Where They Occur

### 6.1. TCP Has Not Reached the Proxy: Cannot Blame Certificates Yet

If `curl` from the client reports a connect timeout, first check DNS, routing, EndpointSlice, NetworkPolicy, proxy interception, firewalls, and the return path. If TCP SYN never reached the destination proxy, no TLS ClientHello was ever sent for a peer certificate to be rejected. A **TCP reset before ClientHello** can also stem from a missing listener, wrong-port routing, or L4 policy, not necessarily mTLS.

### 6.2. TLS ClientHello Arrives Yet Handshake Fails

Possibilities to inspect:

1. Client does not initiate TLS while server requires mTLS; initial plaintext HTTP bytes are rejected as invalid TLS.
2. Server does not require/support matching protocol/version/cipher/ALPN; negotiation fails.
3. Server certificate chain is untrusted by client, or SAN/expected identity mismatches.
4. Client lacks an appropriate workload certificate, or client cert is expired/untrusted by server.
5. CA/SDS failed to issue/push certs, proxy holds an old cert/trust bundle, or config/listener is stale.
6. Node/proxy clock skew makes `notBefore/notAfter` evaluate as invalid.
7. A gateway/port already terminated TLS once, then client/proxy tries TLS origination again improperly (or vice versa).

**A single TLS alert does not pinpoint one unique root cause.** Alerts like `unknown_ca`, `bad_certificate`, `certificate_expired`, `handshake_failure`, and `protocol_version` give clues, yet where the alert originated, TLS version, and peer logs are essential. With TLS 1.3, passive PCAPs may not decrypt some alerts/certificates after ServerHello.

### 6.3. mTLS Handshake Succeeds, Yet Request Is Denied

After certificates and identities authenticate, HTTP/gRPC may return `403 RBAC: access denied`, `401`, gRPC `PERMISSION_DENIED`, or application `403`. This may be **authorization**, JWT/user identity, method/path/header conditions, or app policy. Do not edit `PeerAuthentication` or CA when logs show mTLS completed and the proxy verified the principal, yet AuthZ denied per rule.

### 6.4. Backend HTTP 503 Does Not Mean TLS Alert

A proxy can return `503` when the upstream cluster has no endpoints, connection pool fails, timeout, circuit breaker trips, upstream TLS verify fails, or backend crashes. Proxy systems provide **response flags/details** to classify, though exact names/meanings depend on version. For instance, Envoy may log `UF` (upstream connection failure), `UH` (no healthy upstream), or `NR` (no route); do not lump every `503` into mTLS handshake failure.

| Signal | Prioritized check | Do not jump to |
|---|---|---|
| DNS `NXDOMAIN` | CoreDNS/search path, namespace | Workload cert rejected |
| TCP SYN timeout | Route/NetworkPolicy/interception/return path | Root CA expired |
| TCP RST before TLS | Listener/port/proxy policy, RST origin | Wrong SAN |
| TLS `unknown_ca` / verify failed | Trust bundle/issuer/chain and verify direction | Root CA definitely compromised |
| TLS `bad_certificate`/`certificate_required` | Peer cert, client-auth expectation/EKU/SAN | Application AuthZ deny |
| HTTP 403 with RBAC detail | AuthorizationPolicy/principal/path | mTLS handshake failure |
| HTTP 503 `no healthy upstream` | Endpoint discovery, readiness, cluster health | Every backend's cert expired |
| HTTP 504 upstream timeout | Upstream route/network/app/backpressure | Definitely mTLS handshake error |
| gRPC `UNAVAILABLE` | Status/trailers and proxy/app logs | TCP failed to connect |

## 7. Mesh Policies Have Multiple Layers: Authentication, TLS Origination, and Authorization

### 7.1. Receiver and Sender Policies Are Not Always the Same Config

In standard Istio sidecar mode, **PeerAuthentication** describes how the **server/inbound** side accepts mTLS connections (e.g., `STRICT`, `PERMISSIVE`, `DISABLE`). The **client/outbound** side decides how to send TLS via **DestinationRule** or auto-mTLS detection where applicable. **AuthorizationPolicy** checks access on the workload after determining principal/conditions. Reading only one of the three resources is not enough.

```text
Client Pod
  app HTTP
    |
  outbound proxy
  [route + DestinationRule / auto-mTLS]
    |
    | mesh mTLS or plaintext per config
    v
  inbound proxy
  [PeerAuthentication mTLS accept]
  [AuthorizationPolicy allow/deny]
    |
  server app
```

**Never assume `PeerAuthentication STRICT` automatically turns every client into an mTLS client.** A non-mesh client or bypassed workload can still send plaintext; server-side STRICT will reject it as non-mTLS traffic. Conversely, PERMISSIVE allows accepting multiple formats as configured, without guaranteeing real mesh clients are using mTLS.

### 7.2. Istio PeerAuthentication: Read the Exact Applied Scope

Illustrative example of **server-side STRICT mTLS**:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: api-mtls
  namespace: shop
spec:
  selector:
    matchLabels:
      app: orders
  mtls:
    mode: STRICT
```

Policy scope can be **mesh/root namespace, namespace, or workload selector**; effective precedence depends on Istio's model and version. To know the active rule, inspect all relevant policies and the config received by the proxy. With `portLevelMtls`, remember **the port here is the workload/service target port** per Istio semantics, **not automatically the Service port** the client calls.

```yaml
# Illustrative fragment, do not apply directly
spec:
  selector:
    matchLabels:
      app: orders
  mtls:
    mode: STRICT
  portLevelMtls:
    8080:
      mode: PERMISSIVE
```

The example above creates an exception for **workload port 8080** in the applicable policy context. If Service `port:80` forwards to `targetPort:8080`, do not put `80` in port-level settings expecting the exception to apply to backend TCP/8080.

### 7.3. DestinationRule: Do Not Confuse External-Service TLS with Mesh mTLS

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: orders-client
  namespace: shop
spec:
  host: orders.shop.svc.cluster.local
  trafficPolicy:
    tls:
      mode: ISTIO_MUTUAL
```

Common client-side TLS modes in Istio:

| Mode | Outbound intent | Warning |
|---|---|---|
| `ISTIO_MUTUAL` | Mesh mTLS using Istio-managed workload certs/trust | Requires corresponding upstream mesh endpoint/identity |
| `MUTUAL` | Configured client TLS certificate/key | Manual key/cert management carries risk; do not dump secrets |
| `SIMPLE` | Server-authenticated TLS origination | Does not automatically authenticate client workload via mTLS |
| `DISABLE` | No TLS origination on outbound link per that rule | May violate mesh inbound STRICT policy |
| Unspecified with auto-mTLS | Proxy may auto-select mTLS from endpoint metadata | Depends on Istio setup, policy/discovery, exclusions |

`ISTIO_MUTUAL` is not a way to "add HTTPS" for ordinary public APIs: it uses mesh identity/trust. `SIMPLE` can suit TLS to external services with matching SAN/SNI trust, yet **is not equivalent to identity-based mesh mTLS**. A rule applied broadly to non-mesh services can cause handshake failures.

**Policy sources may live in another namespace**, add subset/portLevelSettings, or conflict across precedence/visibility rules. Inspect the effective config at the outbound proxy rather than concluding from the first YAML file found.

### 7.4. AuthorizationPolicy: Valid Principal Can Still Be Denied

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-readers
  namespace: shop
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/shop/sa/checkout
      to:
        - operation:
            methods: ["GET"]
            paths: ["/orders/*"]
```

This example checks the principal after mesh identity verification (policy principal syntax may **omit** the `spiffe://` prefix seen in URI SANs). A `POST /orders` request or one from SA `billing` may be denied even though the TLS handshake succeeded completely. In Istio, combining multiple ALLOW/DENY/CUSTOM policies and route/operation conditions has specific semantics; **do not assume "having one ALLOW lets all requests in"**.

Special pitfall: a policy allowing only an mTLS principal will not match an out-of-mesh client because peer identity is not established; the safe fix is normally **routing traffic via proper mTLS** or revising gateway/identity design, not adding `principals: ["*"]`.

## 8. Read Effective Configuration, Not Just Manifests in Git

### 8.1. Control Plane Desired State vs. Proxy Applied State

```text
Kubernetes CRDs / mesh config
  PeerAuthentication / DestinationRule / AuthorizationPolicy
             |
             v
Istio control plane (istiod) / xDS + SDS
             |
      config push / ACK / NACK
             |
             v
   Envoy in source and destination Pods
   listeners / routes / clusters / secrets / RBAC
             |
          live traffic
```

Editing a CRD does not prove the config reached the proxy. Proxies may be disconnected, ACK/NACK config updates with errors, run old sidecar versions, hit control-plane errors, hold stale EndpointSlices, or have pending cert issuance. Compare **desired policy** against **actual listeners/clusters/secrets** and rollout/push timestamps.

### 8.2. Easily Confused Situations

| Visible manifest | What proxy actually received | Possible outcome |
|---|---|---|
| PeerAuthentication STRICT applied | Inbound proxy not yet updated | Some Pods behave differently from others |
| DestinationRule ISTIO_MUTUAL | Source proxy still using old plaintext cluster | STRICT inbound rejects it |
| AuthorizationPolicy ALLOW looks right | Proxy also received a broader DENY | 403 despite healthy TLS |
| New leaf Secret | Some proxies still hold old cert/trust bundle | Failures vary by Pod/node/replica |
| EndpointSlice Ready | Source proxy EDS temporarily missing backend | `no healthy upstream` |
| Injection annotation set properly | Pod created before change, lacks sidecar | Client bypasses mesh and lacks identity |

When failures hit only some replicas or one namespace, inspect **per-Pod proxy version/config sync/SDS state** instead of declaring the entire mesh broken.

## 9. Identity and Certificate Provisioning: Lifecycle Matters More Than Days Left

### 9.1. Typical Issuance and Renewal Chain

```text
Kubernetes service account / workload registration
           |
      mesh identity attestation
           |
  CSR / workload identity request
           |
   mesh CA / issuer / identity service
           |
   leaf workload X.509 certificate
           |
  SDS / agent -> data-plane proxy
           |
  mTLS handshake and peer verification
           |
  rotation before leaf expiry
```

In many meshes, workload certs are short-lived and rotate automatically; this is normal design. Failures can stem from **not receiving new certs**, **unreachable issuer**, **skewed CA root rollover**, **proxy not reloading / trust bundle mismatch**, or workload identity changing because of a service account change. Not all cert issues live inside a Kubernetes `Secret`; many proxies receive certificates via **SDS** or an identity API.

### 9.2. Five Common Rotation Failure Patterns

1. **Expired leaf on one proxy:** issuance/agent/SDS failed to issue or load a new cert; failures cluster by Pod/node.
2. **Unsynced trust root rollover:** one side signs leaves with the new CA while peers do not yet trust the new chain; failures can be directional.
3. **Missing intermediate chain:** leaf cert may be fresh/unexpired yet validation fails when the chain cannot be built.
4. **Clock skew:** new cert has `notBefore` ahead of the verifying proxy's clock, triggering not-yet-valid; or proxy thinks valid certs already expired.
5. **Identity drift:** rollout changes namespace/service account/trust domain, so the new cert is valid yet the principal **misses the policy allow list**.

Check whether the **start time of failures** coincides with a rollout, SA change, CA rotation, cert validity transition, control-plane upgrade, or Pod restarts/scaling. Correlation alone is insufficient: inspect actual cert state at both **source proxy and destination proxy**.

## 10. SNI, SAN, ALPN, and Protocol Sniffing: Different Names for Different Things

### 10.1. SNI Does Not Equal Workload Identity

**SNI (Server Name Indication)** is the server name sent in TLS ClientHello to pick a virtual host/cert/filter chain. In a mesh, SNI may be derived from the service name or an internal format per implementation; **SPIFFE ID lives in certificate identity**, not automatically equivalent to DNS SNI. A client sending the right SNI can still fail if the cert URI SAN has the wrong trust domain; conversely, valid trust with SNI matching the wrong listener routes wrongly.

### 10.2. SAN Verification Depends on What Is Being Authenticated

- HTTPS browsers typically verify **DNS hostname** against DNS SAN/cert chain.
- Mesh-to-mesh peers may verify **SPIFFE URI SAN/trust domain** and identity policies.
- Egress TLS origination to external HTTPS upstreams may verify **DNS SAN** and TLS SNI, not mesh SPIFFE ID.
- Gateways may terminate outer TLS and originate mTLS to workloads, creating **two separate verifications**.

Do not run `openssl s_client -servername ...`, see it succeed, and conclude **Istio mTLS** works: without a client workload certificate, that tool normally only tests one-way TLS and may be rejected by STRICT mesh by design. Conversely, if the probe skips the outbound proxy, it uses a **different path from the app**.

### 10.3. ALPN and Sniffing Classify Protocols

HTTP/2, gRPC, HTTP/1.1, or opaque TCP can take different Envoy listeners/filter chains. Wrong Service port naming (`http`/`grpc`/`tcp`) or protocol selection can break L7 routing/telemetry, yet **mTLS L4 handshake** and **HTTP routing** are two separate phases. Sometimes an app completes TCP+TLS fine and then the proxy returns `404/NR` due to HTTP routing; do not blame the CA.

## 11. Data Collection Workflow: Preserve Traffic and State Before Changing the Mesh

### 11.1. Pin Down Cluster/Namespace/Source/Destination

Before running commands, record:

| Field | Illustrative example |
|---|---|
| Cluster context | `prod-east` — use only when authorized |
| Source | Pod `checkout-abc`, namespace `shop`, SA `checkout` |
| Destination | `orders.shop.svc.cluster.local:8080/TCP` |
| Destination workload | Pod `orders-def`, namespace `shop`, SA `orders` |
| Error time | `2026-12-08T10:15:00+07:00`, request ID if present |
| Mesh mode | Istio sidecar, ambient, or Linkerd; exact version |
| Service path | Client Pod → Service VIP → selected endpoint Pod |
| TLS hops | App→proxy, proxy→proxy, gateway→proxy, or passthrough? |
| Symptom | TCP connect fail, TLS alert, proxy 503, RBAC 403, or app 5xx |
| Control | A healthy client/service account on the same path |

Avoid assuming Pods are mesh-enrolled just because the namespace has an injection label: inspect **running Pods** and actual sidecar/ztunnel state. If only one Pod replica fails, record **source/destination Pod UIDs, nodes, and mesh proxy revisions**; the Deployment name alone is not enough.

### 11.2. Observational, Non-Mutating `kubectl` Commands

```bash
# Verify right context/namespace
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get services -o wide

# Labels, service account, and readiness of suspect Pods
kubectl -n shop get pod checkout-abc \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.metadata.labels}{"\n"}{.status.phase}{"\n"}'

kubectl -n shop get pod orders-def \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.status.containerStatuses[*].ready}{"\n"}'

# Service EndpointSlices: right backends and ports?
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=orders -o wide

# Service status/targetPort, plus health/events as needed
kubectl -n shop describe service orders
kubectl -n shop describe pod orders-def
```

Pod and Service names are hypothetical. `kubectl get endpointslices` can return multiple Slices for different IP families/ports; inspect all linked Slices if needed. Commands printing labels/metadata can reveal internal service names; share only what is necessary. Getting `Forbidden` indicates missing **observer RBAC**, not that mesh traffic received 403.

### 11.3. List All Policies Instead of Just One Object

```bash
# Read-only Istio CRDs; CRDs require Istio to be deployed
kubectl -n shop get peerauthentications.security.istio.io
kubectl -n shop get destinationrules.networking.istio.io
kubectl -n shop get authorizationpolicies.security.istio.io
kubectl -n shop get virtualservices.networking.istio.io

# Read details of exact relevant resources
kubectl -n shop describe peerauthentication api-mtls
kubectl -n shop get destinationrule orders-client -o yaml
kubectl -n shop get authorizationpolicy orders-readers -o yaml
```

**Reading only namespace `shop` is not enough** if mesh-wide/root-namespace policies exist or source rules in another namespace export/apply to the destination. A broad deny policy can coexist with multiple allow rules. If those CRDs are absent, check mesh mode/implementation rather than concluding mTLS is off just because Istio CRDs are missing in a Linkerd cluster.

### 11.4. Do Not Habitually Dump Environments and Secrets

Avoid commands like `kubectl get secret -o yaml`, full Pod `env`/`printenv`, or `istioctl proxy-config secret -o json` when unnecessary; they can expose credentials, certificate metadata, or tokens. If analyzing trust anchors is required, extract only **public certificate chains/fingerprints/validity** as authorized, store securely, and never print private keys. Envoy admin endpoints or debug dumps can contain sensitive data and have restricted access; do not expose them on the network or send raw dumps outside the organization.

## 12. Istio Sidecar: Controlled Reading of Proxy/Config/Cert State

### 12.1. Control Plane and Proxy Synchronization

```bash
# Example when istioctl and matching permissions exist
istioctl proxy-status

# Read-only: inspect Envoy proxy of destination Pod
istioctl proxy-config listeners orders-def -n shop
istioctl proxy-config clusters orders-def -n shop
istioctl proxy-config endpoints orders-def -n shop

# On source Pod: upstream clusters and endpoints for orders
istioctl proxy-config clusters checkout-abc -n shop
istioctl proxy-config endpoints checkout-abc -n shop
```

`istioctl proxy-status` helps identify xDS sync status (LDS/RDS/CDS/EDS) and whether proxies are connected to the control plane, yet **SYNCED alone does not prove TLS handshakes succeed or certificates carry the right principal**. `proxy-config` is a point-in-time snapshot of Envoy state; outputs/flags vary across Istio versions. Notice cluster names contain FQDN, direction, port, and subset; avoid inspecting the cluster for a different route and blaming it for the failing request.

### 12.2. Reading Active Proxy Certificates Without Private Keys

```bash
# View active secrets/certificate expiration summary as permitted
istioctl proxy-config secret checkout-abc -n shop
istioctl proxy-config secret orders-def -n shop
```

Depending on Istio version, secret summaries show type, status, serial, cert validity, or root certs. Confirm **active certs and trust anchors on both source and destination**; do not inspect one Kubernetes CA Secret and assume every proxy reloaded it. Never extract certificate private keys. A proxy-presented cert may be a **workload leaf**, whereas gateway inbound HTTPS uses another cert; pick the right secret/context.

If the tool reports proxy not found, the Pod may lack `istio-proxy` (ambient/non-injected), changed UID, belong to another revision, lack API permissions, or hit a CLI/control-plane version mismatch; **do not treat that command error alone as a missing cert**.

### 12.3. Effective Configurations to Compare

| Envoy/xDS state | Question | Warning signs |
|---|---|---|
| **LDS/listeners** | Does the inbound server port have matching mTLS/plaintext/route filter chains? | Wrong port or stale listener |
| **CDS/clusters** | Which upstream cluster and TLS transport socket does outbound choose? | Cluster sending plaintext to STRICT inbound |
| **EDS/endpoints** | Which backend Pod IP/port and health states does the proxy know? | `no healthy upstream` is not automatically a cert fault |
| **RDS/routes** | Which cluster does the HTTP Host/path/SNI route select? | `404 NR` after TLS is usually routing |
| **SDS/secrets** | Which leaf cert/root trust is active and valid on which proxy? | Cert rotation skew across replicas |
| **RBAC filters** | Is source principal, operation/path allowed or denied? | 403 when mTLS is healthy |

If Service `port:80` maps to `targetPort:8080`, inbound proxy listeners at the workload port relate to **8080**, while outbound clusters are indexed by **Service port 80**. Record port numbers at each hop so you do not mistake a port mismatch for a TLS failure.

### 12.4. Collect Logs Only for the Exact Container and Time Window

```bash
# Read-only, bounded to necessary logs
kubectl -n shop logs checkout-abc \
  -c istio-proxy --since=10m --tail=150 --timestamps
kubectl -n shop logs orders-def \
  -c istio-proxy --since=10m --tail=150 --timestamps

# App logs to check whether request arrived
kubectl -n shop logs orders-def \
  -c orders --since=10m --tail=100 --timestamps
```

Container name `orders` is illustrative. Proxy access logs may **not be enabled**, or may use a custom format via Telemetry/mesh config. Having no line in `kubectl logs` does not prove the proxy never received a packet. Enabling Envoy debug logging is an **operational change** adding overhead and potentially exposing payloads/headers; do not enable it broadly in production without approval.

## 13. Reading Proxy Errors: Response Flags, Transport Reason, Identity

### 13.1. Useful Fields in Envoy Access Logs

When logging config enables them, a record may include:

```text
timestamp, downstream_remote_address, requested_server_name,
:authority, :method, path, response_code,
response_flags, response_code_details,
upstream_cluster, upstream_host, upstream_transport_failure_reason,
downstream_peer_uri_san, upstream_peer_uri_san,
duration, x-request-id
```

**Do not assume all these fields are logged.** Envoy access log formats/stream versions and privacy policies vary; a field may be empty because it does not apply, not as proof of a missing cert. URI SANs in logs may be absent if there is no mTLS peer, instrumentation is off, or another proxy terminated the leg. When sharing logs, redact credentials, user IDs, JWTs, query strings, and IPs per policy.

### 13.2. Classifying via Response Flags Without Relying on One Flag Alone

| Envoy signal | Investigation hint | Do not rush to assume |
|---|---|---|
| `UF` | Upstream connection failure; inspect transport reason/socket | All UFs are unknown_ca |
| `UH` | No healthy upstream/endpoint | Wrong root CA |
| `NR` | No route selected or route failure | Definitely blocked by mTLS |
| `UT` | Upstream request timeout | Expired certificate |
| `UC` | Upstream connection termination | Invalid peer certificate |
| `UPE` if present | Upstream protocol error | TLS identity conflict |
| `RBAC` deny details or HTTP 403 | AuthorizationPolicy/proxy authorization | TLS handshake failed |
| `downstream_transport_failure_reason` | TLS/transport issue on **client→inbound proxy** | Outbound client proxy fault |
| `upstream_transport_failure_reason` | TLS/transport issue on **outbound proxy→upstream** | Automatic DNS fault |

Flag vocabularies/meanings vary by Envoy build/version and proxy type. Instead of stopping at `503 UF`, inspect **specific transport failure details** (TLS alert, verification failure, connection reset), upstream cluster/host, endpoint health, TLS policy, and cert/trust chain. A connection refused `ECONNREFUSED` can also produce UF with **no mTLS handshake ever occurring**.

### 13.3. When a Proxy Logs "CERTIFICATE_VERIFY_FAILED"

Ask **which proxy is verifying whose certificate**:

- Outbound source proxy fails verifying **server/upstream certificate** → check upstream identity URI SAN, source trust bundle, issuer chain, TLS origination mode.
- Inbound destination proxy fails verifying **client certificate** → check source workload identity/cert validity, destination trust bundle, and server-side mTLS expectations.
- Gateway HTTP TLS termination fails verifying **browser/client certificate** → that is gateway client-auth policy, not automatically backend mesh mTLS.
- App itself initiates TLS and fails cert verification → check app logs and SSL library; may not even use mesh transport.

When only one direction/family fails, **do not replace the entire mesh root CA** before knowing who distrusts whom. Each verification direction can log on a different proxy.

## 14. Istio mTLS Metrics: Authentication and Access Counters Must Match the Hop

### 14.1. Do Not Misread `connection_security_policy`

In some Istio telemetry setups/versions, request metrics carry labels like `connection_security_policy="mutual_tls"` or source/destination principals. Labels apply **only to traffic actually observed by the proxy/telemetry**; if an app bypasses, a gateway terminates TLS, or ingress is excluded from injection, series may be missing.

```text
# Illustrative PromQL; label names are NOT guaranteed across all meshes/versions
sum by (source_workload, destination_workload, connection_security_policy) (
  rate(istio_requests_total{destination_service_name="orders"}[5m])
)
```

This query is an analysis pattern if your cluster already exposes those metrics; not a new Prometheus config. Separate HTTP request metrics from **TCP connection metrics** and **mTLS handshake metrics**. If a handshake fails before the HTTP parser, `istio_requests_total` may not increment or may behave differently depending on dataplane: **"missing request metrics" does not rule out TLS errors**.

### 14.2. Concurrent Control Signals to Align on One Timeline

- Failing clients broken down by **source workload/SA/namespace** and destination Pod.
- TLS handshake successes/failures (if exposed) from the right proxy and listener/cluster.
- HTTP/gRPC error codes, Envoy response flags/details, chosen upstream endpoints.
- TCP SYN/RST/retransmissions at the right hop, rather than using host-wide packet loss as the mesh failure rate.
- SDS/xDS config ACK/NACK, active cert expiry, and rotation events per Pod.
- Pod readiness/sidecar injection/ztunnel enrollment, restarts, node clocks.
- CA/control-plane availability and issuance errors over time.
- Policy rollout, SA change, and trust domain/bundle rotation timestamps.

Evaluate error rates using the right denominator (connection attempts/request count); **mTLS handshakes can be reused across a connection pool**, so handshake counts do not equal HTTP request counts.

## 15. Linkerd: Identity and mTLS Do Not Use Istio Policies

### 15.1. Commonly Involved Components

In standard Linkerd proxy mode, workloads receive a data-plane sidecar proxy and use an identity service issuing workload identities/certificates per Linkerd design. Concepts to align: **trust anchors**, **identity issuer certificate/key**, proxy identity, policy authorization, and proxy readiness. Do not run `istioctl proxy-config` in a Linkerd-only cluster and conclude certificates are missing.

```text
Linkerd source proxy  -- mTLS --> Linkerd destination proxy
          |                              |
    identity service                 identity service
    trust anchors                    trust anchors
    policy + discovery               server authorization
```

Linkerd certificate identities are typically based on Kubernetes service accounts and configured mesh identity domain; **do not assume the exact Istio SPIFFE URI format**. Inspect peer identities using Linkerd's actual tooling/metrics rather than forcing a `spiffe://cluster.local/ns/...` string into Linkerd policies.

### 15.2. Conditional Read-Only Checks

```bash
# Use only if Linkerd CLI/version and RBAC permissions are available
linkerd check

# List Pods/proxy injection via labels/status in namespace
kubectl -n shop get pods -o wide

# Read proxy logs in the exact known Pod
kubectl -n shop logs checkout-abc -c linkerd-proxy \
  --since=10m --tail=120 --timestamps
```

`linkerd check` verifies many items and sometimes requires broad permissions; if RBAC is insufficient, record **inconclusive** for denied checks. Depending on Linkerd version, CLI/metrics exist to view identity issuer/trust anchor validity and proxy mTLS status. Check docs for your organization's deployed version rather than copying CLI flags from another release.

### 15.3. Root Rotation and Issuer Rotation Differ

Linkerd deployments separate **trust anchors** (roots/CAs trusted by proxies) from the **identity issuer cert/key** used to sign leaf identities. If the issuer rotates while still trusted by existing root anchors, changing the whole trust store may not be needed; if trust anchors rotate out of sync, old and new proxies may reject each other. Do not edit/merge issuer key secrets to fix timeouts before understanding the actual certificate chain and lifecycle.

## 16. Istio Ambient, ztunnel, and Waypoint: Do Not Look for Nonexistent Sidecars

### 16.1. Ambient Takes a Different Path Than Sidecars

In Istio ambient, a Pod may **lack an `istio-proxy` container** yet still be enrolled in L4 mesh via **ztunnel** on the node; waypoint proxies can handle L7 traffic when configured. Ztunnel uses a secure mesh transport protocol (such as HBONE) per implementation; HTTP/gRPC authz can be enforced at waypoints while L4 mTLS/identity happens at ztunnel.

```text
client app (no sidecar)
     |
node ztunnel / capture
     |       secure mesh transport / HBONE
     v
dest node ztunnel ---- optional waypoint L7 policy ---- destination app
     ^                       ^
 L4 identity               HTTP authz / route
```

This diagram is logical; exact waypoint paths and redirection/rerouting depend on target objects and config. Do not assume a waypoint always sits on every flow, especially L4-only or exempt traffic.

### 16.2. Implications for Log Collection

- `kubectl logs POD -c istio-proxy` returning "container not found" can be **normal** in ambient.
- Verify whether the Pod is properly **ambient-enrolled**, which node's ztunnel handles it, which waypoint serves the Service/namespace, and which policies are effective.
- mTLS metrics/logs in **ztunnel** differ from sidecar proxies; L7 policy errors may live in the waypoint.
- Direct Pod IP calls, hostNetwork, gateway/waypoint routes, and excluded ports may behave differently; do not say "ambient is enabled" to prove every individual flow is intercepted.

**Do not apply sidecar-specific rules like `PeerAuthentication DISABLE` or port-level exceptions to ambient on old assumptions.** Some mTLS modes are tightly constrained in ambient and unsupported configs may be rejected/ignored; check feature support for your exact Istio version before designing changes.

## 17. Gateway, Egress, and TLS Termination: At Least Two Authentication Legs

### 17.1. Ingress Gateway and Mesh mTLS Are Two Separate Hops

An Internet client may speak HTTPS to the ingress gateway. The gateway presents a certificate for the public hostname, e.g. `api.example.test`; after terminating TLS, the gateway acts as a **mesh client workload** and can use a **different workload identity** to call `orders.shop.svc.cluster.local` over mTLS.

```text
Browser/user                         Mesh gateway                    Backend
  HTTPS api.example.test:443          proxy workload                  orders Pod
      |                                   |                               |
      | -- TLS server-auth to gateway --> |                               |
      |    DNS SAN api.example.test       |                               |
      |                                   | -- mesh mTLS to orders ---->  |
      |                                   |    URI SAN: gateway identity  |
      |                                   |                               |
      | <-------- HTTP response ----------|<------------------------------|
```

The browser does not need to know the backend's SPIFFE cert; the backend usually authenticates the **gateway workload principal** (not the end user). If the browser authenticates a client certificate to the gateway, that is **frontend mTLS** and does not replace mesh mTLS between gateway and backend. An `HTTP 403` may come from gateway AuthZ, backend AuthZ, or the application: identify **which component emitted the response**.

### 17.2. Gateway TLS Modes Have Different Meanings

| Gateway mode/path | Who terminates TLS? | What to inspect |
|---|---|---|
| **SIMPLE** (TLS server auth) | Gateway terminates client TLS | Gateway DNS SAN, cert/key, SNI, HTTP route |
| **MUTUAL** (gateway client-auth) | Gateway terminates TLS, verifies external client cert | Client CA/trust, SAN/identity from external client |
| **PASSTHROUGH** | Gateway forwards TLS by SNI; upstream terminates TLS | SNI/filter chain, upstream TLS cert, app listener |
| **AUTO_PASSTHROUGH** in supporting configs | Gateway passes through via mesh metadata/service routing | Version/cluster design, SNI, endpoint metadata |

These are common Istio Gateway concepts; Gateway API versions and different controllers have distinct APIs/semantics. An HTTPS connection entering `PASSTHROUGH` is not decrypted by the gateway for HTTP inspection; do not use gateway HTTP route logs to prove whether the backend was called.

### 17.3. Egress TLS and Mesh mTLS Are Easily Conflated

Suppose a mesh workload calls `https://payments.external.example`. An egress gateway can terminate mesh mTLS from the workload and originate HTTPS/TLS to the external server using DNS SAN—**those are two TLS sessions with two different trust stores/identities**:

```text
Pod outbound mesh proxy -> egress gateway [mesh mTLS, SPIFFE]
egress gateway           -> external service [HTTPS/TLS, DNS SAN]
```

An `unknown_ca` error toward the external service may involve the **egress gateway's public TLS CA bundle**, not the Pod-to-Pod mTLS trust root. If the external endpoint requires a client cert of its own, that is mTLS **under an external PKI**, not automatically the Pod's SPIFFE cert. Name the exact hop and authenticating component.

## 18. Missing Proxy Workloads, Excluded Ports, and Mesh Bypass Paths

### 18.1. Signals to Check

- Namespace labeled for injection **after Pods were created**; old Pods may lack sidecars.
- A Deployment opts out of injection or specifies another revision; do not assume from the namespace label that every Pod matches.
- Traffic excluded by inbound/outbound ports/IP ranges, or the application explicitly connects to a host/proxy bypassing interception.
- `hostNetwork: true` Pods, special gateway proxies, or non-standard CNI redirects; routes may skip ordinary Envoy listeners.
- Source Pod from an unenrolled namespace calling a destination with PeerAuthentication STRICT.
- Destination container/proxy not ready or xDS unsynced, causing failures on only certain replicas.
- Workload uses direct Pod IP or external DNS instead of Service DNS, altering endpoint metadata/auto-mTLS expectations.

When the source proxy is genuinely absent or not intercepting, a **DestinationRule elsewhere** cannot magically turn plaintext app traffic into TLS. A STRICT destination may reject connections from non-mesh clients. Conversely, bypassed traffic returning HTTP 200 may be a **violation of mTLS security goals**, so do not test availability alone.

### 18.2. Checking Injection on a Specific Pod

```bash
# Read-only: verify container names on actual Pod, not just namespace label
kubectl -n shop get pod checkout-abc \
  -o jsonpath='{.spec.containers[*].name}{"\n"}{.metadata.annotations}{"\n"}'

# Check serviceAccount and pod/node placement
kubectl -n shop get pod checkout-abc -o wide
kubectl -n shop get pod orders-def -o wide
```

`.metadata.annotations` can hold internal info; extract only injection/revision-related fields and avoid pasting raw Pod YAML into public tickets. With ambient, missing `istio-proxy` is normal: verify ztunnel enrollment. "One Pod works, another fails" can come from differences in revision/version, service account, xDS sync, sidecar mode, node clock, or EndpointSlice selection.

## 19. Packet Capture, TLS Handshake, and Observation Limits

### 19.1. How Far Packet Captures Help Confirm Connectivity

Suppose source outbound → backend over TCP/8080 goes via client sidecar mTLS. At different measurement points:

```text
[Client application]    [Outbound proxy]   [Network]   [Inbound proxy]   [Server app]
        A                       B             C              D               E

A->B: possibly HTTP plaintext / app TLS
B->D: mesh mTLS (over the network)
D->E: possibly HTTP plaintext
```

If capture at E shows plaintext HTTP while B→D shows unreadable payload, that **can be by design**: mTLS is only on the mesh leg. If capture at B/D shows TCP retransmissions without a TLS handshake because the capture started mid-session on a pooled connection, you cannot say "connection lacks mTLS". Check connection initiation, proxy config/metrics, and peer identity.

### 19.2. Read-Only BPF Capture Example (Still Has Operational Impact)

```bash
# Designated Linux node/interface, only within an authorized window
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 10.244.2.17 and port 8080'

# If source IP and port of flow are confirmed
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 192.0.2.10 and port 8080'
```

**Note:** Addresses here are examples; CNI overlays, eBPF, ambient HBONE, and NAT change wire tuples/ports compared to Pod ports. Packets to the backend may ride inside tunnel/encapsulation that `port 8080` on `eth0` misses. Verify **exact interface and tuple at each point** rather than assuming unseen packets in BPF were dropped. Run only with host/node permissions and a secure storage plan; PCAPs can contain sensitive metadata and TLS payloads.

### 19.3. Wireshark Cannot Always Read Certificates and Alerts in TLS 1.3

TLS 1.3 encrypts handshake messages after ServerHello; mid-path packet captures will not always show leaf certificates/alerts in plaintext. ClientHello usually shows version/ciphers/ALPN/SNI unless ECH is used, yet **SNI is a hostname/route hint**, not an authenticated workload SPIFFE identity. If connections are reused, captures may contain no handshake at all.

Better evidence of **verified peer identity** usually comes from proxy metadata/access logs/cert summaries, rather than trying to decrypt mTLS traffic with private keys. **Do not export key logs/private keys to personal machines** to prove HTTP traffic; if your organization authorizes lab decryption, follow policy and data limits.

### 19.4. Distinguishing Who Emitted TCP RST or TLS Alert

| Observation | Evidence | What is still missing |
|---|---|---|
| Client SYN never reaches server proxy | Capture at client egress and destination ingress | Node route/NetworkPolicy/return path |
| SYN reaches proxy, immediate RST before ClientHello | Listener/active REJECT/port mismatch | Cannot conclude cert is wrong |
| ClientHello reaches server proxy, TLS alert/close | Possible TLS/protocol/identity mismatch | Verification logs on both peers/cert chain/clocks |
| TLS handshake completes, inbound RBAC denies | TLS success + AuthZ deny | Policy principal/method/path |
| Proxy→server app refused | D→E failure after mTLS | App listener/port/readiness |
| Envoy 503 no healthy upstream | EDS/health/cluster unavailable | Insufficient to blame trust CA |

When TCP proxies, LBs, waypoints, gateways, or sidecars sit on the path, **an RST can be re-emitted/translated by a middlebox**. Record the capture point and both sides before attributing RST origin.

## 20. Verifying Certificates Without Leaking Private Keys

### 20.1. Information Extractable Once You Have a Public Certificate

In a **lab** or when authorized staff provide an approved **public X.509 certificate** file, you can read:

```bash
# Local file containing public cert ONLY, NO private key
openssl x509 -in public-workload.crt -noout \
  -subject -issuer -dates -serial -fingerprint -sha256

# Inspect SAN/Key Usage/EKU of the public certificate
openssl x509 -in public-workload.crt -noout -text
```

Never search for or copy Secrets containing `tls.key` out of a cluster. `openssl x509` only describes the **file being read**, not whether that cert is active in the proxy handling traffic. When comparing multiple Pods, use **serial/fingerprint, issuer, validity, URI SAN** from summaries or authorized public certs, without sending private keys.

### 20.2. `openssl s_client` Is Useful Yet Not a Default Mesh mTLS Test

```bash
# Example only against an authorized HTTPS endpoint with valid DNS hostname
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -showcerts
```

This command can display the chain presented by an HTTPS server; **success on a public HTTPS gateway does not prove proxy-to-proxy mTLS**. Against a STRICT inbound mesh port, `s_client` from outside the mesh lacks a **client workload certificate**, so rejection can be expected policy behavior. `s_client` verification results also depend on CA files and how the tool checks hostnames; `-servername` mainly sets SNI and **does not automatically enforce full hostname verification** across all OpenSSL versions. Avoid `-verify 0` or skipping cert checks to declare a service safe.

### 20.3. You Do Not Need to "See Every Private Key" to Verify Rotation

A useful report can state:

```text
Source proxy leaf:
  SPIFFE URI SAN = spiffe://cluster.local/ns/shop/sa/checkout
  notBefore     = 2026-12-08T09:00:00Z
  notAfter      = 2026-12-09T09:00:00Z
  issuer        = mesh intermediate A
  fingerprint   = <redacted/public summary>

Destination proxy trust:
  active roots  = root A + root B (intentional during rollout)
  config sync   = SYNCED
  peer identity = spiffe://cluster.local/ns/shop/sa/checkout

Observation:
  mTLS established; 403 due to AuthorizationPolicy mismatch
```

All values above are **hypothetical**. When you only need to isolate access rights, there is no reason to pull entire certificate chains/payloads out of the cluster. The goal is identifying **which identity the peer verified**, not "possessing every key".

## 21. Clock Skew, CA Outage, and Rotation: Timeline Decides

### 21.1. Simulated Timeline

| UTC time | Event | Appropriate evidence |
|---|---|---|
| 08:00 | Cluster nodes synced; traffic normal | mTLS/HTTP success |
| 09:00 | CA issuer begins issuing leaves from new intermediate | CA issuance logs |
| 09:02 | 80% of proxies receive new trust bundle | Secret/SDS summaries |
| 09:03 | One node loses control-plane reachability | xDS/SDS/agent logs |
| 09:10 | Source Pod on that node fails verifying some upstream certs | Upstream transport failure details |
| 09:12 | Trust bundle on that node still holds old version | Public root fingerprints/status |
| 09:20 | Owner restores SDS distribution per change | Config/cert sync |
| 09:22 | mTLS handshakes recover, app errors drop | Proxy logs + request success |

This sequence **aligns with trust bundle propagation lag**, yet still requires ruling out other paths/identities/filter chains. If a peer cert is expired, separate **leaf expiry** from CA trust mismatch. If notBefore/notAfter look valid while a node clock is skewed, node/proxy logs and NTP/clock diagnostics are the key evidence.

### 21.2. Proper Rollover Does Not Delete the Old CA Immediately

When rotating roots/trust anchors, a safe plan usually requires an **overlap phase where peers trust both old and new chains** before widely issuing new leaves; details depend on PKI/mesh and rollout strategy. Deleting the old root immediately can break unrotated workloads; keeping the old root forever also expands trust risk unnecessarily. Operations workers should not edit CA bundles themselves; present **windows, completion criteria, and rollout/rollback** to security/platform owners.

### 21.3. Clocks and Pod Resources

Pod restarts, OOM kills, CPU throttling, DNS latency to CA/control plane, egress NetworkPolicy blocking CA/SDS, full node disks, or xDS connection flaps can all break rotation. Look for concurrent events rather than checking expiration dates alone. Do not switch the **entire mesh to PERMISSIVE** to "keep the app running", as that creates a downgrade vulnerability when no other plaintext block exists.

## 22. Case Study A — STRICT Destination, Client Lacks Mesh Proxy

**Simulated context:** Namespace `shop` deploys `PeerAuthentication STRICT` for `orders`. New client Pod `checkout` has a sidecar and gets HTTP 200 from `orders`; client `legacy-worker` in another uninjected namespace sends plaintext HTTP to the same ClusterIP and receives resets/503.

### 22.1. Facts

```text
Destination orders:
  PeerAuthentication: STRICT for workload TCP/8080
  inbound Envoy listener: mTLS expected
  Pod Ready: true
  EndpointSlice: 10.244.2.17:8080, ready=true

Client checkout:
  contains istio-proxy sidecar
  outbound cluster uses mesh mTLS
  outbound request -> orders:8080 => HTTP 200

Client legacy-worker:
  no istio-proxy / not ambient enrolled
  sends HTTP plaintext directly to orders PodIP:8080
  inbound proxy sees non-TLS bytes / fails TLS handshake
  application orders has no request log for failed attempt
```

If packets directly reach the inbound proxy and no valid TLS handshake begins, this matches **mTLS policy mismatch from an unenrolled client**, not "server certificate expired". To prove it, inspect proxy presence, TCP/TLS bytes or server transport failure logs, inbound policy, and the same Service endpoint.

### 22.2. Do Not Fix by Unconditionally Disabling STRICT

The proper direction is usually **onboarding the client onto the mTLS path** (mesh/revision/ambient enrollment, appropriate gateway) or designing an owner-approved exception channel. Switching the whole namespace to `PERMISSIVE` may restore traffic yet **trades away workload authentication** while hiding rollout injection gaps. Any justified exception needs a threat model, port/source scope, audit, and expiration—never treat PERMISSIVE as the default fix.

**Post-check:** existing and onboarded clients both establish valid mTLS peer identities; `orders` logs successful requests; unauthorized plaintext traffic remains rejected on paths requiring STRICT.

## 23. Case Study B — DestinationRule Forces Plaintext Toward a STRICT Upstream

**Simulated context:** `checkout` has a sidecar, yet after a `DestinationRule` update, only traffic from namespace `shop` calling `orders` fails; namespace `ops` still gets 200.

### 23.1. Watch Policies Applied at the Source

```yaml
# Simulated DestinationRule fragment in source namespace
spec:
  host: orders.shop.svc.cluster.local
  trafficPolicy:
    tls:
      mode: DISABLE
```

```text
Source checkout proxy:
  upstream cluster to orders has no TLS transport socket
  HTTP bytes sent plaintext toward orders:8080

Destination orders proxy:
  PeerAuthentication STRICT
  requests mesh mTLS peer authentication

Result:
  TLS negotiation cannot succeed, proxy transport failure/503
```

**Unlike Case A:** the source **has a sidecar**, yet **effective config** disables TLS toward that exact upstream. Compare DestinationRules by namespace/host/subset/port, `checkout` xDS cluster transport socket, `orders` inbound listener, and logs on both sides. Do not assume every `DestinationRule DISABLE` found in the cluster applies to the flow: visibility and specificity rules can prevent a policy from taking effect.

### 23.2. Conclusion and Post-Check

If the outbound cluster clearly lacks TLS, inbound is STRICT, request traces match, and the DISABLE rule targets that destination, there is strong basis for **mismatch between client TLS origination and server mTLS requirement**. Owner aligns the rule with mesh mTLS discovery (auto-mTLS or `ISTIO_MUTUAL` per design), deploys under change control, and verifies xDS sync.

Do not change server `PeerAuthentication` to DISABLE to accommodate a misconfigured client unless that is an approved **security architecture change**. Post-check mTLS peer identity/HTTP success, healthy sources, and blocked unauthorized sources.

## 24. Case Study C — Expired Leaf Certificate on One Replica

**Context:** `orders` has three Pods. Only requests load-balanced to `orders-3` fail TLS; `orders-1`/`orders-2` succeed. An engineer inspects `kubectl get secret root-ca`, sees the root is valid for years, and concludes there is no certificate error.

### 24.1. Control Pattern

| Factor | Pod 1/2 | Pod 3 |
|---|---|---|
| Destination service account | `orders` | `orders` |
| App readiness | Ready | Ready |
| Inbound mesh leaf cert | Valid | **Expired** at time T |
| Root trust certificate | Valid | Valid |
| SDS connection/rotation | Healthy | Issuance or SDS stalled |
| Traffic from same source | mTLS OK | TLS verification failure |

A valid root CA **says nothing** about each proxy's leaf cert. Pod 3's proxy may hold an expired cert due to agent/CA reachability, denied identity requests, node clock skew, or failed SDS updates. Check Pod 3's cert summary, CA/agent logs, Pod revision/clock, and source-side verification failure reason.

### 24.2. Evidence and Action

If source verification sees Pod 3's peer cert expired, other Pods serving the same Service succeed, and Pod 3 actively presents an expired leaf, conclude **certificate rotation failed on one proxy**. Owner investigates CA/SDS issuance/transport and remediates per runbook; **do not** blindly extend cert lifetimes or skip certificate validation. Once fixed, the active cert has valid dates, source proxy verifies it, and all endpoint replicas serve requests.

**Limit:** if errors happen only on Pod 3 while its cert is still valid, inspect xDS cluster/endpoint routing, node CNI path, local policies, and sidecar readiness before blaming leaf expiry.

## 25. Case Study D — Skewed Trust Bundle Rollover Across Namespaces

**Context:** CA rotation is transitioning intermediate/root from A to B. Namespace `shop` received the trust bundle supporting chain B; namespace `ops` still holds root A only. New workloads in `shop` present cert chain B; client proxies in `ops` fail verification.

```text
Before rotation:
  All workloads leaf signed by A, all peers trust A

During rotation:
  shop source/destination proxies trust A+B
  ops source proxy trusts A only
  new shop backend leaf signed by B

Ops client -> new shop backend:
  TCP established
  TLS handshake initiated
  source-side verify: unknown CA / chain not trusted
```

This differs from a **SPIFFE URI SAN mismatch**: trust verification fails **before identity can even be accepted**, even though the URI SAN string matches. Compare **active trusted roots** on the source proxy, issuer/chain on destination, cert issuance timestamps, SDS rollout, and control-plane connectivity.

Pay special attention: older Pods still using A-signed leaves continue working; failures correlating with **Pod age/revision** can look intermittent. Do not delete root A before all old workloads rotate and all proxies trust B; do not edit PKI secrets yourself. Owners must verify overlap/rollback/timing of rotation.

## 26. Case Study E — Service Account Changed, mTLS Works Yet AuthZ Denies

**Simulated context:** A team switches Pod `checkout` from service account `checkout` to `checkout-v2` during rollout. Immediately, `GET /orders/123` returns `403`; proxy logs report mTLS established and authorization denied.

```text
Old verified principal:
  cluster.local/ns/shop/sa/checkout

New verified principal:
  cluster.local/ns/shop/sa/checkout-v2

AuthorizationPolicy allow list:
  principals: [cluster.local/ns/shop/sa/checkout]
  operation: GET /orders/*
```

**Root cause is not an expired cert:** the new workload cert is completely valid for `checkout-v2`, yet the **principal misses the policy**. Investigate via Pod `spec.serviceAccountName`, proxy-authenticated principal, effective AuthorizationPolicy, and actual method/path. A DENY or CUSTOM authz policy can also cause 403, so identify the exact rule/decision detail.

### 26.1. Do Not Fix by Over-Broadening Allows

The owner must confirm whether `checkout-v2` is a legitimate service account authorized to read orders. If yes, update the policy **narrowly by identity/method/path** after security review; if not, roll the deployment back to the right SA/identity. Do not add wildcard principals or switch to PERMISSIVE to silence 403s.

**Post-check:** `checkout-v2` accesses only approved paths, principals outside the allow list remain denied, mTLS/HTTP succeed, and audit records preserve the exact caller identity.

## 27. Case Study F — Clock Skew Makes a Valid Cert "Not Yet Valid"

**Context:** One node loses time sync; Pods on that node intermittently fail verifying newly rotated certificates. Cert `notBefore` is 10:00 UTC, while one node's clock reads 09:48 UTC.

```text
Certificate (public summary):
  notBefore = 2026-12-08T10:00:00Z
  notAfter  = 2026-12-09T10:00:00Z

Peer node actual host clock:
  2026-12-08T09:48:00Z
  certificate not yet valid relative to peer clock

Healthy nodes:
  synchronized clock at 10:00 UTC
  TLS handshake successful
```

Across TLS stacks, invalid time can trigger `certificate verify failed`, `bad_certificate`, or other transport failure messages. **Check the actual clock of the verifying peer**, not just the investigator's laptop time. Also inspect source and destination nodes, CA issuance time, NTP/PTP logs, and container clocks.

If evidence matches, the owner fixes **node time synchronization** and cert issuance/scheduling, rather than backdating `notBefore` by days or disabling cert validation. Post-check mTLS to/from Pods on that node, external TLS endpoints, and time-sensitive apps; note token/JWT expiry can also break under clock skew.

## 28. Case Study G — 503 No Healthy Upstream Mistaken for mTLS Failure

**Context:** Client `checkout` calls `orders` via sidecar and receives HTTP 503, with no TLS verify errors. Proxy logs record `UH`/`no healthy upstream` (flag name may vary by version).

### 28.1. Check Endpoints Before Certificates

```text
Kubernetes Service orders:
  DNS A -> ClusterIP 10.96.42.10
  port 8080 -> targetPort 8080

EndpointSlice:
  orders Pod 1, ready=False
  orders Pod 2, terminating=True
  no healthy eligible endpoints for new traffic

Source proxy:
  EDS shows no usable upstream for orders
  responds HTTP 503 without opening new TLS connection
```

If the proxy cannot select an endpoint, **no upstream TLS handshake ever happened** to blame on mTLS certs. Check Pod readiness, EndpointSlices, labels, rolling updates, proxy EDS sync, and endpoint health; do not disable `PeerAuthentication`. One client getting 503 while another succeeds can come from **stale EDS or endpoint subsets/traffic splitting**, so inspect xDS states per source.

### 28.2. Conclusion and Post-Check

Concluding **upstream discovery/health** is justified if the source proxy shows zero healthy upstreams and EndpointSlice lacks eligible endpoints in the same window. Owner fixes readiness/rollout/selection policy rather than rotating CAs when no TLS verify attempt occurred. Post-check mTLS on healthy backends and HTTP request success.

## 29. Case Study H — Gateway HTTPS OK Yet Backend Mesh mTLS Fails

**Context:** Browser accesses `https://api.example.test` and the frontend TLS handshake succeeds. The ingress gateway returns `503`, and the backend has no access log for the request. One team claims "the public HTTPS cert is valid so it can't be TLS."

### 29.1. Two Hops to Read Independently

```text
Browser -> ingress gateway:443
  TLS server certificate DNS SAN api.example.test: VALID
  HTTPS request enters gateway

Ingress gateway -> orders.shop.svc.cluster.local:8080
  gateway's mesh identity: cluster.local/ns/ingress/sa/gateway
  backend PeerAuthentication STRICT
  outbound gateway cluster set to plaintext/incorrect TLS mode
  upstream mTLS handshake fails
  gateway sends HTTP 503 to browser
```

Healthy frontend TLS **only covers browser→gateway**, not gateway→backend mTLS. If the backend requires authz for the gateway principal, the handshake could also succeed followed by **403**; distinguish proxy upstream transport reasons from RBAC logs. Check gateway workload/cert/sidecar behavior, DestinationRule/auto-mTLS upstream cluster, backend policy, and LB/endpoint health.

### 29.2. SNI and Certificates at the Gateway

Gateway `SIMPLE` typically terminates HTTPS; `PASSTHROUGH` lets the backend terminate TLS; `MUTUAL` can require a client cert from the **external client**. If route config has the wrong TLS mode/SNI, the gateway can fail routing even before the mesh hop. Failures on one hop are not fixed by replacing every certificate SAN. Post-check: browser TLS validation, HTTP business endpoint, valid gateway→backend peer identity, preserved AuthZ, and zero upstream failures in logs.

## 30. Case Study I — Ambient Waypoint Denies at L7 Even Though ztunnel mTLS Is OK

**Simulated context:** Namespace `shop` is enrolled in Istio ambient. API `orders` accepts TCP connections via ztunnel with L4 mTLS established per telemetry. Request `GET /orders/123` receives 403 while TCP connect works fine.

### 30.1. Path to Observe

```text
Client Pod checkout (no sidecar)
    |
client ztunnel -> HBONE/mTLS -> waypoint L7 -> target ztunnel/Pod
                       |
             AuthorizationPolicy L7
             checks source principal and path
                       |
                   HTTP 403 deny
```

This diagram is an illustrative logical flow; exact ztunnel/waypoint routing depends on ambient attachment/config. The fault may be **L7 authorization at the waypoint**, not ztunnel mTLS. Do not run `kubectl logs checkout -c istio-proxy` since ambient workloads may have no sidecar; inspect ztunnel/waypoint enrollment and metrics/logs per your deployment's procedure.

### 30.2. Separating Identity from HTTP Routing

If ztunnel authenticated the peer identity and the waypoint policy denied the path, mTLS certs may be completely healthy. Check effective `AuthorizationPolicy` on the waypoint/destination, HTTP method/path, principal, and request ID; avoid applying sidecar-style PeerAuthentication changes unsuitable for ambient. Post-check both allowed and denied paths to preserve security.

## 31. Case Study J — Linkerd Identity Issuer Rotation Breaks Only One Group of Proxies

**Context:** A Linkerd mesh uses trust anchors and an identity issuer. After rotating the issuer certificate, one group of older proxies has not received trust updates or failed identity certificate rotation, while another group serves normally.

### 31.1. Simulated Control Table

| Factor | OK group | FAIL group |
|---|---|---|
| Proxy has mesh identity | Yes | Yes, yet cert/issuer/trust state skewed |
| Issuer/leaf validity | Valid | Old/expired leaf or untrusted issuer chain |
| Trust anchors | Active bundle includes new issuer chain | Active trust mismatched |
| Source client identity | Matching SA | Matching SA; not a source policy issue |
| Proxy log | mTLS established | Identity TLS verification/issuance failure |
| Pod readiness | Ready | Ready or degraded |

Check `linkerd check` (as permitted), identity service/control-plane logs, proxy identity state/public trust cert metadata, and cert root/issuer changes on the timeline. Do not run `istioctl proxy-config secret` or edit Istio CRDs because this is **Linkerd**. If certs are issued by a new issuer while trust anchors remain old, chain verification can fail; determine **which root signed which issuer** before fixing.

### 31.2. Post-Check

Preserve Linkerd's security model: peer identities verify after trust sync, authorization policies still restrict the right sources, application traffic recovers across previously failing sources/destinations, and certs do not require exporting private keys. Plan proper PKI overlap/rollback; do not "re-tag identities with dummy certs" to bypass the error.

## 32. Common Misconceptions About mTLS and Workload Certificates

| Misconception | Correct interpretation |
|---|---|
| "HTTPS exists so mesh mTLS is running" | May only be browser→gateway TLS; mesh hop is separate |
| "DNS resolves so certificates are OK" | DNS does not prove TCP/TLS |
| "Pod Ready proves sidecar identity is valid" | Probes do not check all mTLS peers |
| "Same service account name means same trust chain" | CA/root/trust bundle and trust domain must be checked |
| "SNI and SPIFFE ID are the same string" | SNI is route/server name; SPIFFE URI SAN is workload identity |
| "Cert CN suffices instead of SAN" | Identity matching typically uses URI SAN, DNS SAN for HTTPS |
| "Unexpired cert means mTLS must succeed" | Issuer, CA trust, SAN, EKU, clock, and TLS mode still matter |
| "Root CA is unexpired so all leaves are unexpired" | Each leaf has its own validity period |
| "PeerAuth STRICT enables client-side TLS automatically" | Inbound expectation differs from outbound origination |
| "DestinationRule ISTIO_MUTUAL is public HTTPS server TLS" | Mesh identity/trust differs from public HTTPS |
| "PERMISSIVE is always safe because the app returns 200" | Can allow plaintext/bypass authenticated identity |
| "mTLS success guarantees app user authorization" | Workload AuthN differs from AuthZ/user auth |
| "HTTP 403 is a TLS handshake failure" | Usually an HTTP responder and AuthZ or app denial |
| "Every Envoy 503 is a cert error" | Can be EDS, routing, upstream refused/timeouts |
| "No sidecar means no mesh" | Ambient uses ztunnel/waypoint |
| "No iptables rules seen means no mTLS" | eBPF/CNI/ambient use different dataplanes |
| "openssl s_client to STRICT failing means mesh is broken" | Tool lacks valid client identity so failure may be expected |
| "TLS 1.3 PCAP always shows certificate text" | Handshake certs/alerts can be encrypted |
| "Just rotate the cert in Kubernetes Secret" | SDS/identity service/proxy active state may be independent |
| "Mass-rebooting Pods fixes rotation" | Destroys traces, causes outage, masks CA/connectivity root causes |
| "Replacing root CA is the fastest fix for 403" | 403 may be AuthZ principal/path |
| "A Service uses the same principal for all callers" | Each source workload SA/namespace identity differs |
| "Policy in Git is definitely active in Envoy" | Needs ACK/sync, effective listeners/clusters/secrets |
| "xDS SYNCED means certs are valid" | Config sync and TLS peer verification are separate checks |
| "mTLS encryption guarantees end-to-end app-to-app payload encryption" | Proxies may terminate before passing plaintext to the app |

**Principle:** whenever you see "TLS" in a log, record **who is speaking TLS to whom and on which hop**; whenever you see "identity", record **workload principal and trust domain**; whenever you see "denied", identify **which proxy/gateway/app authorization policy denied it**.

## 33. Decision Flow: From Symptom to mTLS/Identity/Certificate

```mermaid
flowchart TD
    A["App/gRPC client reports error across service mesh"] --> B["Pin down source Pod/SA, destination, port, time, mesh mode"]
    B --> C{"Do DNS and TCP to proxy/backend work?"}
    C -->|"No"| D["Check route, Service/EDS, NetworkPolicy, listener, gateway"]
    C -->|"Yes"| E{"Are TLS ClientHello and peer mTLS handshake present?"}
    E -->|"No"| F["Client uninjected/unenrolled, bypass, DestinationRule plaintext, wrong port"]
    E -->|"Present yet fails"| G["Identify which proxy verifies which peer and TLS transport failure"]
    G --> H{"Reason: trust/expiry/identity/protocol?"}
    H -->|"CA/issuer/chain"| I["Compare active trust bundles, SDS, cert chains on both sides"]
    H -->|"notBefore/notAfter"| J["Check leaf expiry, node clocks, CA rotation"]
    H -->|"SAN/principal"| K["Compare trust domain, namespace/SA, SPIFFE URI"]
    H -->|"TLS/SNI/ALPN"| L["Check gateway mode, listener/filter chain, protocol"]
    E -->|"mTLS success"| M{"HTTP/gRPC outcome?"}
    M -->|"403/RBAC"| N["Compare authenticated principal and AuthorizationPolicy"]
    M -->|"503/504"| O["Check response flags/details, EDS, upstream TCP/HTTP"]
    M -->|"200 yet business error"| P["Application, backend, user auth, tracing"]
    F --> Q["Compare OK source vs FAIL source, version/revision, network path"]
    I --> Q
    J --> Q
    K --> Q
    L --> Q
    N --> Q
    O --> Q
    P --> Q
    D --> Q
    Q --> R["Document evidence, limits, owner, and security impact scope"]
    R --> S["Approved change + post-check mTLS, AuthZ, HTTP, and negative sources"]
```

This diagram is for **choosing the next measurement**, not an automated root-cause classifier. One proxy might fail handshakes due to untrusted new certs while another backend is unhealthy; isolate each specific flow rather than lumping all HTTP 503s into "CA outage".

## 34. Practice Exercises with Answers

**Exercise 1.** Service DNS `orders.shop.svc.cluster.local` returns the right ClusterIP, yet TCP SYN times out before reaching the destination proxy. Can you conclude the certificate expired?

*Answer:* No. The TLS handshake never started; check routes, Service dataplane/EDS, NetworkPolicy, CNI, listeners, gateways, and return paths first.

**Exercise 2.** In Istio sidecar mode, destination has `PeerAuthentication STRICT`, while the client has no proxy and sends plaintext HTTP. Which failure fits?

*Answer:* The inbound proxy requires an mTLS peer; plaintext from a non-mesh client can fail handshake/reset per current behavior. Inspect injection/enrollment and source routing; do not disable STRICT by default.

**Exercise 3.** Client has a sidecar yet outbound `DestinationRule tls.mode: DISABLE` talks to inbound STRICT. Is this an expired CA or a policy mismatch?

*Answer:* Matches **mismatch between outbound plaintext and inbound mTLS requirement**. Inspect effective upstream cluster transport socket, rule scope, server listener, and logs, then the owner fixes origination per design.

**Exercise 4.** Envoy access log returns `503 UH no healthy upstream`, and EndpointSlice shows all endpoints NotReady. Should you inspect certificates?

*Answer:* First inspect **backend discovery/health/readiness/EDS**; no upstream TLS attempt may have occurred. Certs only become central if transport logs show handshake/verification failures after selecting an endpoint.

**Exercise 5.** After a deploy changes service account `checkout` to `checkout-v2`, the new TLS peer identity is valid, yet requests return `403 RBAC deny`. Root cause?

*Answer:* The authenticated principal does not match `AuthorizationPolicy` or method/path/conditions. Compare SA/spec/proxy principal/AuthorizationPolicy; do not rotate CAs or disable mTLS.

**Exercise 6.** A leaf cert is unexpired, yet the peer fails with `unknown_ca`. What to check?

*Answer:* Peer trust bundle and issuer chain, root/intermediate rollover, active SDS state. An unexpired cert does not guarantee the chain reaches an accepted trust anchor.

**Exercise 7.** Only one replica fails with `certificate expired` while the root CA is valid. Is that a contradiction?

*Answer:* No. **Leaf validity** and CA validity are separate; compare active leaves on each replica, SDS issuance/rotation, xDS connectivity, and node clocks.

**Exercise 8.** URI SAN in a leaf cert is `spiffe://cluster.local/ns/shop/sa/checkout`. Which segments represent namespace and SA?

*Answer:* `shop` and `checkout`, per the illustrative naming pattern. `cluster.local` is the trust domain; it is not a DNS URL for clients to open.

**Exercise 9.** Cluster trust domain changes from `cluster.local` to `prod.example`, while the policy still allows only the old principal. New certs are signed by a trusted CA, yet requests get 403. Why?

*Answer:* The new principal/URI SAN **does not match the allow list/alias policy**. Check trust-domain aliases/federation and principal matching; a trusted CA does not automatically allow every SA.

**Exercise 10.** `SNI=orders.shop.svc.cluster.local` matches, yet the peer cert's URI SAN has the wrong service account. Can mTLS identity verification fail?

*Answer:* Yes. SNI selects the server/filter chain; peer identity typically checks URI SAN/trust domain and authorization. They are not automatically the same thing.

**Exercise 11.** `openssl s_client` from a laptop without a client certificate is rejected by a STRICT mesh port. Can you conclude the mesh is broken?

*Answer:* No. The tool lacks a trusted workload certificate; rejection can be **proper security behavior**. Test mTLS from an enrolled proxy with valid metadata/certs.

**Exercise 12.** A TLS 1.3 PCAP shows no plaintext server certificate. Can you conclude the server sent no cert?

*Answer:* No. Many handshake messages after ServerHello are encrypted; use proxy TLS verification logs/cert summaries at the right hop instead of expecting passive captures to decrypt everything.

**Exercise 13.** Browser sees a valid public HTTPS cert, yet the gateway returns `503`. Have we ruled out gateway→backend mTLS failures?

*Answer:* No. Browser→gateway and gateway→mesh backend are **two different TLS/identity legs**. Inspect upstream TLS policy, gateway workload principal/CA, endpoints, and response flags.

**Exercise 14.** Source proxy logs `UF`, yet `upstream_transport_failure_reason` mentions no TLS and the upstream Pod port refused. Is the root cause definitely SAN mismatch?

*Answer:* No. `UF` describes an upstream connection failure, not solely certificates. If RST comes from no listener on the port, investigate targetPort/app first.

**Exercise 15.** A Pod lacks an `istio-proxy` container, yet the cluster uses ambient and the Pod is ztunnel-enrolled. Is the missing sidecar a fault?

*Answer:* No. Ambient uses ztunnel/waypoint per config; check enrollment and evidence on the right component without forcing sidecar inferences.

**Exercise 16.** Ambient ztunnel protects L4 mTLS, yet the waypoint returns HTTP 403. What to inspect?

*Answer:* L7 AuthorizationPolicy on the waypoint, principal/method/path, and request identity; do not blindly change the CA or apply sidecar mTLS policies.

**Exercise 17.** `istioctl proxy-status` reports `SYNCED`, yet client requests still get 503. Can you say mTLS is definitely fine?

*Answer:* No. xDS sync does not confirm TLS handshakes/authorization or healthy backend endpoints. Check TLS/transport logs, active certs, listeners/clusters/EDS, and request IDs.

**Exercise 18.** A Kubernetes Secret holds the new root CA, yet the source proxy still trusts the old root. Which reflects runtime?

*Answer:* The active trust bundle inside the **source proxy/SDS** and xDS update state. Desired Secrets do not prove the proxy loaded them; do not dump private keys.

**Exercise 19.** Client proxy fails verifying `not yet valid` on one node; leaf `notBefore=10:00Z` while the node clock is `09:48Z`. How to handle?

*Answer:* Check/fix node clock sync through the owner, CA issuance validity, and NTP/PTP events; do not disable TLS verification or arbitrarily extend cert dates.

**Exercise 20.** An AuthorizationPolicy ALLOWS `GET /orders/*` for `checkout`. A `POST` request from the exact same principal gets 403. Is the cert necessarily wrong?

*Answer:* No. mTLS identity may be fine while method/path fails to match the allowed operation. Inspect the policy plus request method/path/route.

**Exercise 21.** In Istio, `portLevelMtls: 8080` is set while Service has `port:80`, `targetPort:8080`. Which port does the policy target?

*Answer:* Port-level mTLS applies to **workload port 8080**, not automatically Service port 80. Inspect the actual listener and controller config.

**Exercise 22.** A Linkerd mesh has a new issuer; you run `istioctl proxy-config secret` and see no proxies. Is that enough to conclude Linkerd identity hasn't issued certs?

*Answer:* No. Use **Linkerd** tooling/identity control plane, active trust anchors/issuer/leaves, and version-appropriate proxy logs. Istio tools do not reflect Linkerd.

**Exercise 23.** Proxy mTLS handshake succeeds, yet the app returns HTTP 500 and database queues rise. Is that an mTLS failure?

*Answer:* Not yet shown. Transport/authentication passed; the error may be in the app/DB backend. Correlate request ID, app logs, timings, and metrics; do not rotate certificates.

**Exercise 24.** Only one client source fails even though destination Pod, Service, and certificate are identical to other sources. Why compare source identities?

*Answer:* Outbound policies, source SA/namespace, injection, trust bundles/SDS, and AuthorizationPolicies can differ per client. One working service-to-service path does not prove all principals are allowed.

**Exercise 25.** A team proposes switching PeerAuthentication STRICT to PERMISSIVE to fix timeouts immediately. What is the right response?

*Answer:* Decline changing it without evidence. First separate TCP/TLS/AuthZ, source/client enrollment, and effective proxy configs; PERMISSIVE can allow plaintext and degrade security goals. Any legitimate exception needs owner/security review, tight bounds, and rollback.

### 34.1. Synthesis Exercise: From 503 to Root Cause

Suppose after a rollout you observe:

```text
orders Service:
  DNS and EndpointSlice ready, targetPort=8080
Source checkout:
  sidecar present, outbound cluster no TLS transport socket
Destination orders:
  inbound PeerAuthentication STRICT for 8080
  inbound logs non-TLS bytes; app no request log
Client response:
  HTTP 503 from outbound proxy
Control plane:
  DestinationRule at source namespace with tls.mode=DISABLE
```

**Question:** What can be concluded and what must not be done?

*Answer:* Evidence supports **client outbound sending plaintext due to DestinationRule DISABLE, conflicting with inbound STRICT**, with no evidence of expired certs. Verify the rule's effective scope/port and logs for the same request, then the owner fixes outbound TLS origination to a valid mesh mode; **do not** switch the server to PERMISSIVE/DISABLE or open network-wide whitelists. Post-check mTLS verified peer identity, HTTP 200, plaintext traffic still rejected, and healthy sources unregressed.

### 34.2. Synthesis Exercise: Separating 403 from TLS Verify Failed

A new client uses SA `reports-v2` and already has a valid mTLS authenticated principal. Endpoint `/reports` returns HTTP 403; another client with SA `reports` gets 200. `AuthorizationPolicy` ALLOWS only the old principal. Where is the fault?

*Answer:* **Workload authorization principal mismatch** caused by the SA change; the policy allowing the old principal does not allow the new one. If `reports-v2` is legitimate under least privilege, the owner updates the allow rule narrowly. Otherwise, roll back the SA config. Do not edit trust roots or allow all service accounts; verify denied sources remain denied.

## 35. mTLS, Workload Identity, and Certificate Investigation Report Template

The following template contains **simulated data** to illustrate a reproducible report, not evidence from any real cluster. Fill in conclusions only when **runtime data from both sides** is present.

| Field to record | Simulated example |
|---|---|
| Ticket/owner | INC-MESH-004, Platform + Security + Orders team |
| Time/timezone | 2026-12-08T10:15:00+07:00 to 10:30 |
| Cluster, namespace, revision | `prod-east` / `shop` / actual recorded Istio revision |
| Source | Pod `checkout-abc`, SA `checkout`, node A |
| Destination | `orders.shop.svc.cluster.local:8080`, Pod `orders-def`, SA `orders`, node B |
| Mesh type | Istio sidecar (not ambient), verified version |
| Designed traffic | HTTP app→proxy, mesh mTLS proxy→proxy, HTTP proxy→app |
| DNS/IP | Service VIP and EndpointSlice accurate, backend Ready |
| L4 transport | TCP established to inbound proxy; no IP routing failure |
| Symptom | Source outbound proxy HTTP 503, target app sees no request |
| Source cert summary | URI SAN `spiffe://cluster.local/ns/shop/sa/checkout`, notAfter valid |
| Destination cert summary | URI SAN `spiffe://cluster.local/ns/shop/sa/orders`, valid |
| Active trust bundles | Both proxies hold root/trust per mesh design |
| PeerAuthentication | STRICT on inbound workload TCP/8080 |
| Effective DestinationRule | `tls.mode: DISABLE` on source outbound cluster |
| AuthorizationPolicy | Allow exists for checkout; handshake never reached authz |
| Proxy transport detail | Inbound sees plaintext/non-TLS, upstream fails before HTTP |
| xDS/SDS | Proxies synced, yet outbound transport socket uses wrong mode per rule |
| Control | Another source uses ISTIO_MUTUAL/auto-mTLS and gets HTTP 200 |
| Excluded hypotheses | CA expiry, DNS failure, no healthy upstream (within measured flow) |
| Root cause in measured scope | Outbound TLS origination mismatch against STRICT inbound |
| Gaps | Other sources/ports unverified; cannot claim whole mesh |
| Proposed change | Owner aligns outbound rule with mesh mode; security review |
| Security checks | Unauthorized plaintext blocked; denied principals remain denied |
| Rollback/monitoring | Change ID, timestamp, rollback, mTLS/HTTP telemetry |
| Post-check | HTTP succeeds, peers authenticated, no TLS verify failures, other sources unregressed |

### 35.1. Writing a Conclusion with the Right Confidence Level

> "During 10:15–10:30, requests from `checkout` to `orders.shop.svc.cluster.local:8080` resolved DNS and had ready upstream endpoints. `checkout` outbound Envoy used a cluster **with no TLS transport socket** per `DestinationRule tls.mode: DISABLE`, whereas `orders` inbound Envoy enforced `PeerAuthentication STRICT` on workload port 8080 and logged non-TLS bytes; the backend received no requests. A control test from another mTLS client to the same endpoint succeeded. These facts **support a mismatch between outbound plaintext origination and inbound mTLS requirements on the inspected flow**. The system owner must adjust TLS origination with change/security review rather than relaxing STRICT to bypass the error. Post-change checks must verify mTLS peer identities, business HTTP, and continued denial of unauthorized callers."

If you only have `kubectl get peerauthentication` and a browser `curl` 503, **you must not** write that conclusion. Instead:

> "Observed HTTP 503 from one client, yet have not identified which proxy emitted the status, whether upstream TCP/TLS was established, nor collected xDS/SDS configs or response flags/details. Open hypotheses include no healthy upstream, wrong TLS origination, cert trust mismatch, and AuthorizationPolicy. Requesting access logs with request IDs from source and destination proxies, EndpointSlices, effective clusters/listeners, public certificate metadata, and policies within scope."

### 35.2. Protecting Data in Reports

- Do not attach **private keys, CSRs containing secret keys, service account tokens, JWTs, full Kubernetes Secrets, or full Envoy config dumps** to public ticket systems.
- When proving cert identity, record **public issuer, serial/fingerprint, SAN, notBefore/notAfter** after classification/redaction.
- Do not copy real URI SANs/trust domains to public channels if they reveal sensitive topology/namespaces; use redacted IDs per policy.
- Store packet captures strictly within scope and retention policy; TLS payloads may be encrypted, yet IPs/hostnames/SNIs/timestamps remain sensitive metadata.
- Do not decrypt packets in production without authorization from data/security owners.

### 35.3. Before–After Change Verification Matrix

| Check path | Before change | Required after change |
|---|---|---|
| Failing client → destination | HTTP 503/TLS mismatch | mTLS established, business request OK |
| Healthy client → same destination | HTTP 200 | Still 200, no latency/error increase |
| Non-mesh/plaintext client → STRICT destination | Rejected | **Remains rejected** by design |
| Wrong service account → protected path | AuthorizationPolicy deny | **Remains denied** with accurate audit |
| Valid source principal → allowed path | May fail due to mTLS | Allowed for exact method/path, identity logged |
| Gateway → destination | Record TLS mode/identity per hop | Public HTTPS and mesh hop intact |
| Workload certs | Record issuer, SAN, expiry, active trust | No stale/expired certs; rotation continues |
| LB/EndpointSlice | Record ready backends | No `no healthy upstream` introduced |
| IPv4/IPv6 (if present) | Separate per family | Previously healthy family unharmed |
| Planned rollout/restart | Record baseline/proxy revision | New source/dest Pods continue receiving identities |

A change that makes `curl` return 200 while letting **non-mesh clients enter via plaintext** can be a **security failure**, not a successful incident resolution. Reports require both **availability** and **authentication/authorization guarantees**.

## 36. Operational Checklist and Key Takeaways

- [ ] Pinned down **exact cluster/context, namespace, source/destination workload, Pod/SA, port, time, and request ID**.
- [ ] Identified whether the mesh is **Istio sidecar, Istio ambient, Linkerd, or another implementation**, avoiding wrong-mesh tools/policies.
- [ ] Mapped exact **TLS hops**, separating app→proxy, proxy→proxy, gateway→proxy, and proxy→app.
- [ ] Separated **DNS/IP/routing/TCP failures** from **TLS handshakes**: without ClientHello, do not claim cert verify failure.
- [ ] Checked Service VIP/EndpointSlice/targetPort/Pod readiness; did not blame certs for `503 UH` when no healthy endpoints exist.
- [ ] Checked **source proxy presence/enrollment**, excluded ports, direct-IP/bypass traffic, and sidecar revisions.
- [ ] Read `PeerAuthentication` across mesh/namespace/workload scopes and **workload port** in port-level overrides.
- [ ] Read `DestinationRule`/auto-mTLS **at the source** and effective upstream cluster TLS mode, not just a YAML file in Git.
- [ ] Checked `AuthorizationPolicy` / gateway/waypoint policies when **mTLS succeeds yet 403 occurs**, not confusing AuthN with AuthZ.
- [ ] Identified **which proxy is verifying which peer's certificate**; separated inbound vs. outbound TLS verification.
- [ ] Checked **SPIFFE URI SAN, trust domain, namespace, service account/principal**, not confusing SNI with SPIFFE.
- [ ] Inspected `notBefore`/`notAfter`, issuer/intermediate/root chain, EKU where relevant, and active trust anchors.
- [ ] Checked **active certs at the exact proxy/SDS**, not just Kubernetes Secrets or unverified public cert files.
- [ ] Checked **xDS/SDS sync**; recognized SYNCED does not prove mTLS/HTTP works.
- [ ] Compared certs/issuers/trust bundles **between OK Pod and FAIL Pod**, recording public fingerprints/serials as permitted.
- [ ] Aligned **CA rotation/issuer rollovers, node clocks, identity service connectivity, and proxy restarts** on the timeline.
- [ ] For Linkerd, used **Linkerd identity/trust anchors/issuer** instead of applying Istio CRDs.
- [ ] For ambient, checked **ztunnel and waypoint** instead of looking for `istio-proxy` in sidecarless Pods.
- [ ] For ingress/egress, separated **public TLS certificates, gateway client mTLS, and mesh mTLS** on their respective hops.
- [ ] If TLS 1.3 capture hides certificates, used proxy metadata/logs; **did not decrypt using keys**.
- [ ] Read **response flags/details and transport failure reasons**; did not treat every `UF`, `UH`, `503` as a trust error.
- [ ] Distinguished `SNI`, `SAN`, `ALPN`, HTTP Host/path, and application identity.
- [ ] Confirmed **which component logged 403/503/504** and whether the request reached the app Pod.
- [ ] Did not relax `STRICT→PERMISSIVE`, `DISABLE`, add wildcard principals, disable hostname verification, or swap CAs for a "quick test".
- [ ] Did not collect private keys, tokens, Secrets, or expose Envoy admin debug endpoints to unauthorized networks.
- [ ] Documented **observations, hypotheses, evidence, limits, owner, change/rollback**, and security impact.
- [ ] Post-change, tested **mTLS success with valid source**, AuthZ allowing right scope, and **continued rejection of plaintext/invalid principals**.
- [ ] Post-checked business HTTP/gRPC, TLS gateway, healthy sources, and ongoing drift-free certificate rotation.

### Key Takeaways

**mTLS is more than "having a certificate".** A mesh mTLS session requires **connectivity to the right proxy**, compatible TLS origination and inbound expectations, a trusted certificate chain, **matching workload identity/SPIFFE principal**, and validity against real clocks. After authentication, **AuthorizationPolicy and the application** can still reject requests on mismatched identity or permissions. Envoy HTTP 503 is sometimes just an empty upstream endpoint list or connection refused, not TLS at all.

A reliable workflow is **pin down source/destination/TLS hop → verify DNS/TCP and proxy enrollment → read effective client/server TLS policies → compare active certs/URI SAN/trust anchors/SDS/clocks → inspect response flags and AuthZ → correlate with HTTP/gRPC request ID → apply approved change → verify both availability and security**. Never alter Services, gateways, mTLS policies, or PKI by guesswork; conclusions must rest on evidence from both sides at the right timestamp.
