# TLS Termination, Certificate Secrets, and Renewal Responsibilities

> **Chapter:** Ingress and Gateway  
> **Context:** Kubernetes lets external clients reach cluster Services and Pods over HTTP/HTTPS via controllers such as an **Ingress controller** or **Gateway API controller**. Exposing HTTPS requires more than a routing rule: the system must have a valid certificate for the hostname, a protected private key, a well-designed **TLS termination** point, and an operational process for **issuing, renewing, rotating, and monitoring** certificates. Putting `secretName` in YAML does not automatically issue or renew a certificate; a healthy Service does not mean Internet HTTPS is secure. This lesson walks from the TLS handshake, trust boundaries, and Ingress/Gateway configs to production certificate operations.

## Learning objectives

After this lesson, you will be able to:

1. Describe the TLS handshake, **SNI**, **SAN**, certificate chains, private keys, and validation of domain, validity window, and CA.
2. Distinguish **TLS termination at a cloud load balancer**, **at Ingress/Gateway**, **TLS passthrough**, and **TLS re-encryption to backends**; understand why encrypting client → edge alone is not end-to-end TLS.
3. Create and inspect a `type: kubernetes.io/tls` Secret with `tls.crt` and `tls.key`, understanding namespace scope, chain order, certificate/key matching, and private key protection.
4. Write a `networking.k8s.io/v1` Ingress with `spec.tls.hosts`, `secretName`, `rules.host`, `ingressClassName`, and matching backend Service port.
5. Write a `gateway.networking.k8s.io/v1` Gateway API HTTPS listener, `tls.certificateRefs` pointing to a Secret, and an `HTTPRoute` attached to the Gateway; distinguish ownership across Gateway, Route, and GatewayClass.
6. Practice with a small HTTP app and a self-signed certificate **for lab use only**, verifying TLS via hostname/SNI without disabling certificate validation.
7. Distinguish between **Secret updated**, **controller reloaded new certificate**, **load balancer actually serving new certificate**, and **client trusting new chain**.
8. Explain the **ACME HTTP-01/DNS-01** lifecycle, `cert-manager`, `Issuer/ClusterIssuer`, `Certificate`, `CertificateRequest`, and `Order/Challenge` when installed.
9. Design automated renewal, expiry alerting, DNS/CA failure safeguards, key rotation, revocation/compromise handling, and controlled rollbacks.
10. Build an investigation runbook for HTTPS failures caused by hostname, chain, expired certificate, wrong-namespace Secret, controller not watching, Gateway references, DNS, ingress address, upstream TLS, or Service endpoints.

---

## 1. What does TLS protect in an HTTP flow into Kubernetes?

TLS (*Transport Layer Security*) provides a protective layer between **two ends of a TLS connection**:

- **Server authentication:** The client verifies that the server presents a certificate matching the domain and accepted by a trusted trust anchor.
- **Encryption in transit:** Application payloads after connection setup are protected from eavesdroppers along the TLS-protected segment.
- **Data integrity:** TLS detects certain unauthorized modifications in transit.

When accessing:

```text
https://app.example.test/
```

the client typically verifies that the server certificate has a SAN covering `app.example.test`, is within its validity window, chains to a trusted CA, and satisfies client security policies.

**Key decision:** TLS only protects **the segment where it terminates**. If TLS terminates at the ingress proxy and the proxy sends plaintext HTTP to the Pod, the ingress-to-Pod hop is **not protected by TLS** from the initial HTTPS connection. That can be a valid design inside a trusted network zone, but it should not be called "end-to-end encryption."

### 1.1. Client-to-Pod model

```mermaid
flowchart LR
    U["Browser / API client"] -->|"HTTPS: TLS session A"| LB["External LB / ingress edge"]
    LB -->|"HTTP or HTTPS: session B"| GW["Ingress/Gateway proxy if separate tier"]
    GW -->|"HTTP or HTTPS: session C"| S["Backend Service"]
    S --> P1["Pod A"]
    S --> P2["Pod B"]
```

In this diagram, `Service` is a logical backend discovery/routing layer, not necessarily a separate TLS session boundary. The real path depends on where listeners and proxies sit and whether a cloud LB terminates TLS upstream or forwards TCP.

A simpler flow might be:

```text
Client --HTTPS--> Ingress controller --HTTP--> Service → Pod
```

Or:

```text
Client --HTTPS--> Gateway --new HTTPS--> Service → Pod
```

Or:

```text
Client --intact TLS via TCP proxy--> Backend Pod terminates TLS itself
```

**Do not equate the names "Ingress" or "Gateway" with the termination point.** These APIs describe/configure traffic paths; actual termination depends on the controller and infrastructure.

### 1.2. HTTPS does not replace Authorization

Even with a valid certificate:

- A server TLS certificate **does not** replace OAuth/OIDC, JWT, session auth, or application authorization.
- Ingress/Gateway **does not by default** create NetworkPolicies or protect Pods from direct in-cluster access.
- Secrets containing private keys must be guarded by RBAC and security policies.
- TLS does not guarantee the backend executes business logic properly or validates inputs.
- TLS does not prevent certificate expiration or DNS misconfiguration.

In production, HTTPS is just **one layer** in a security model alongside DNS, WAF, RBAC, Secret management, app auth, logging, and observability.

---

## 2. TLS certificates: certificate, public key, private key, and CA

An X.509 certificate contains fields such as:

| Component | Meaning |
| --- | --- |
| **Subject / SAN** | Domain identities the certificate is allowed to authenticate |
| **Public key** | Public key bound to the certificate |
| **Issuer** | CA or entity that issued the certificate |
| **notBefore / notAfter** | Validity time window |
| **Key usage / Extended Key Usage** | Intended usage of the key/certificate, such as server authentication |
| **Signature** | Issuer's signature over the certificate contents |
| **Serial number** | Identifier assigned by the CA |
| **Certificate chain** | Leaf certificate plus intermediate certificates needed for the client to build a trust path |

The private key is **never disclosed to clients**. The TLS endpoint uses the private key to prove control over the key corresponding to the public key in the certificate.

### 2.1. Leaf certificate and certificate chain

Trust diagram:

```mermaid
flowchart TD
    ROOT["Root CA: trust anchor already on client"] --> INT["Intermediate CA certificate"]
    INT --> LEAF["Leaf certificate: SAN app.example.test"]
    LEAF --> END["TLS server presents leaf + intermediate chain"]
    CLIENT["Client"] --> VERIFY["Verify hostname, validity, chain, policy"]
    END --> VERIFY
    ROOT --> VERIFY
```

Servers typically present the **leaf certificate first**, followed by the necessary intermediate certificates. The Root CA is normally already in the client's trust store and does not need to be included in the chain sent by the server.

**Missing intermediates** can cause some clients to fail with `unable to get local issuer certificate` even when the leaf certificate has the right hostname and is unexpired.

### 2.2. SAN matters more than Common Name

In modern HTTPS, clients verify **Subject Alternative Name (SAN)**. Putting only CN in Subject without a SAN can cause browsers/clients to reject the certificate.

For example, a certificate for:

```text
DNS:app.example.test
DNS:api.example.test
```

is not automatically valid for:

```text
admin.example.test
```

For wildcards:

```text
*.example.com
```

this typically covers one subdomain level such as `api.example.com`, and does not automatically cover `example.com` or `a.b.example.com`. Always inspect actual certificate SANs and client hostname-matching rules.

### 2.3. Correct DNS does not guarantee correct TLS

DNS `app.example.test` may point to the right ingress IP while Services and Pods are Ready, yet if the served certificate is for `api.example.test`, clients still **must reject** TLS verification.

Conversely, a valid certificate for a domain does not mean DNS points to the right endpoint or the firewall allows port 443.

Investigate **DNS → reachability → TLS handshake/certificate → HTTP routing → backend** layer by layer; never infer a bad certificate solely from a `curl` timeout.

---

## 3. SNI, Host header, and certificate selection

### 3.1. SNI in TLS ClientHello

**Server Name Indication (SNI)** lets the client indicate the desired server name at the very start of TLS, before any HTTP request is sent.

For example:

```text
SNI = app.example.test
```

An ingress proxy serving multiple domains on the same `IP:443` can use SNI to select the right certificate:

```text
IP:443
  ├── app.example.test → certificate A
  ├── api.example.test → certificate B
  └── admin.example.test → certificate C
```

If the client omits SNI, sends an unmatched SNI, or the controller lacks a matching certificate, the proxy may serve a **default certificate** or reject the connection depending on configuration.

### 3.2. Host header vs. SNI

Conceptual sequence:

```text
TCP connect
  ↓
TLS ClientHello + SNI
  ↓
Certificate selection and handshake
  ↓
HTTP request containing Host/:authority
  ↓
Ingress/Gateway host/path routing
```

SNI operates at the TLS step; `Host` (HTTP/1.1) or `:authority` (HTTP/2) lives inside the HTTP payload decrypted at the TLS termination point.

Changing the `Host` header in an HTTP request **does not fix a wrong SNI** on the established TLS connection. To test a domain against a specific IP, intentionally use `curl --resolve` or `--connect-to`, not just `-H 'Host: ...'`.

### 3.3. `curl --resolve` preserves hostname identity

The example below assumes the ingress has a reachable IPv4 address; replace `REACHABLE_INGRESS_IP` with the real IP:

```bash
curl --resolve app.example.test:443:REACHABLE_INGRESS_IP \
  https://app.example.test/
```

`curl` still uses `app.example.test` in the URL for hostname verification and SNI, while connecting to the specified IP. Do not run this example with the literal placeholder IP.

For a self-signed lab certificate, supply the trust anchor via `--cacert` instead of disabling verification with `-k`. We will practice this shortly.

---

## 4. Four common TLS handling patterns

### 4.1. Termination at Ingress controller/Gateway

```text
Client --TLS--> Ingress/Gateway controller
                 |
                 | decrypt HTTP, route by host/path
                 v
               Service → Pod over HTTP
```

Advantages:

- Proxy sees HTTP host/path/headers to apply L7 routing.
- Easy to apply uniform HTTPS policies, redirects, timeouts, and traffic observability.
- Backend apps can stay simple, accepting internal HTTP.

Notes:

- Proxy → Pod hop may be **plaintext**.
- Private keys are handled in the proxy/controller runtime.
- Must verify Secret reload behavior, selected certificate, and default certificate.
- Never assume all external traffic hits the right controller automatically; DNS, external LB, firewalls, and Route/Gateway rules still apply.

### 4.2. Termination at cloud LoadBalancer before ingress

```text
Client --TLS--> Cloud LB
                 |
                 | decrypted HTTP
                 v
               Ingress / Service → Pod
```

Here the certificate may be managed in the **cloud certificate store**, not a Kubernetes Secret. An Ingress TLS Secret inside the cluster may **not** be the certificate Internet clients actually see if the LB terminated TLS upstream.

Some setups perform **double TLS**:

```text
Client --TLS A--> Cloud LB --TLS B--> Ingress/Gateway --HTTP--> Pod
```

Each session has its own certificate, hostname verification, and owner. You cannot infer from an Ingress's certificate that the cloud LB certificate renewed successfully.

### 4.3. TLS re-encryption to backend

```text
Client --TLS A--> Gateway
                    |
                    | Terminate and route
                    |
                    └--TLS B--> Backend Service/Pod
```

This creates **two independent TLS sessions**. The gateway/proxy becomes a trusted endpoint capable of reading plaintext HTTP between the two encrypted sessions.

Must configure:

- HTTPS backend protocol.
- Upstream ServerName/SNI as needed.
- Trust roots/certificate validation for the backend.
- Right ports and health checks.
- Client authentication/mTLS policy if required.

**Enabling HTTPS to the backend while skipping certificate validation does not achieve true backend identity protection.** Backend TLS for Ingress typically uses controller-specific annotations; Gateway API offers policies such as `BackendTLSPolicy` in supporting versions/implementations.

### 4.4. TLS passthrough

```text
Client --end-to-end TLS--> Backend Pod
         TCP/L4 proxy
```

The L4 proxy does not terminate TLS; the backend owns the certificate/private key and directly verifies clients if needed.

Consequences:

- Gateway/proxy cannot inspect HTTP paths/headers of the encrypted stream for L7 path routing.
- Can route by SNI or L4 metadata depending on API/controller.
- Backend certificate lifecycle belongs to the backend/secret deployment owner.
- Edge HTTP observability, WAF, and L7 policies are limited.

**Do not assume standard Ingress API supports passthrough solely via `spec.tls`:** `spec.tls` describes standard termination; passthrough is a controller-specific feature or a Gateway API pattern using appropriate protocol/Route kinds with explicit implementation support.

### 4.5. Pattern comparison table

| Pattern | Who owns leaf private key? | Does proxy see HTTP? | Proxy → backend hop |
| --- | --- | --- | --- |
| Ingress/Gateway terminate | Ingress/Gateway or referenced Secret | Yes | HTTP or re-encrypted if configured |
| Cloud LB terminate | Cloud cert manager/LB | LB sees it; downstream depends on topology | HTTP or new TLS |
| TLS re-encryption | Edge and backend have separate keys/certs | Edge does | Second HTTPS session |
| TLS passthrough | Backend/application | No at L4 proxy | Intact TLS |
| Edge mTLS | Edge has server key; client has client credential | Yes after authentication | Depends on architecture |

If a compliance requirement states "encrypt in transit to Pod," clarify **which network hops** require TLS rather than simply checking an HTTPS box in the browser.

---

## 5. What does a `kubernetes.io/tls` Secret store?

Example TLS Secret in namespace `tls-edge-lab`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-tls
  namespace: tls-edge-lab
type: kubernetes.io/tls
data:
  tls.crt: <BASE64_OF_PEM_CERTIFICATE_CHAIN>
  tls.key: <BASE64_OF_PEM_PRIVATE_KEY>
```

This is a **structural template**; the two placeholder values are not valid Base64 and must not be applied literally.

### 5.1. Two standard keys

| Key | Contents | Notes |
| --- | --- | --- |
| `tls.crt` | PEM leaf certificate and intermediate certificates when needed | Place leaf first, intermediates after per controller guidelines |
| `tls.key` | PEM private key matching the leaf certificate | Must remain secret, with restricted read permissions |

`type: kubernetes.io/tls` helps tools and controllers recognize certificate/key pairs. **API acceptance of a Secret does not guarantee X.509 validation, SAN, key match, chain trust, and expiration all pass.** Controllers may perform deeper checks, reporting errors in status or logs after Secret creation.

### 5.2. Base64 is not encryption

In manifests/API, the `data` field uses Base64 to encode bytes. Any principal allowed to read the Secret can decode Base64 and recover the private key.

This means:

- **Never commit** `tls.key` or Secret YAML containing real `data.tls.key` to a public repository.
- Restrict `get/list/watch secrets` permissions, especially in namespaces holding certificate private keys.
- Protect etcd/backups and configure **encryption at rest** per cluster policy where needed.
- Never print Secret YAML into CI logs, tickets, or group chats.
- Never send private keys to third-party diagnostic tools.

### 5.3. Should `stringData` be used for certificates?

The Secret API offers `stringData` for plaintext input, yet placing private keys directly into `stringData` manifests easily leaves them in Git history, logs, or reviews. Moreover, `stringData` has caveats with server-side apply. For production operations, prefer dedicated certificate/Secret mechanisms such as cert-manager, external secrets operators, or approved secret management.

### 5.4. Secret is a namespaced resource

In standard Ingress:

```yaml
metadata:
  namespace: tls-edge-lab
spec:
  tls:
    - secretName: demo-tls
```

`demo-tls` must be found by the controller in the **Ingress's namespace** per Ingress semantics. There is no valid `other-namespace/demo-tls` syntax for `Ingress.spec.tls[].secretName`.

Gateway API provides `certificateRefs` with its own namespace/reference rules, yet you still must not assume one namespace has automatic permission to read another namespace's private keys; it depends on support and `ReferenceGrant`/policy for cross-namespace references.

### 5.5. The Secret is used by the controller, not mounted into backend Pods by default

In ingress TLS termination, the controller needs to read the TLS Secret to configure certificates. Backend Pods receiving HTTP may **not need** this Secret at all.

Do not blindly mount private keys into every backend Pod "just in case." Every copy of a key increases exposure surface, whereas termination may require the key only at the controller/edge.

### 5.6. When updating a Secret, do app Pods need a restart?

There is no universal answer:

- **Backend Pods** receiving only HTTP do not need a restart to load an ingress certificate.
- **Ingress/Gateway controllers** usually watch Secrets and update TLS config, though reload behavior and latency depend on the implementation.
- **Cloud LBs** may use certificates in a cloud store, not watching cluster Secrets directly.
- **Apps terminating TLS directly** may require file reload, signals, or Pod replacement depending on runtime.

Therefore, after rotating a Secret, always **verify the actual certificate served on the HTTPS port**. A `secret/demo-tls configured` line is not proof of completed rotation.

---

## 6. Verifying certificate and private key before putting them into the cluster

### 6.1. Inspect certificate without exposing the private key

On a machine with OpenSSL and valid PEM files:

```bash
openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -serial

openssl x509 -in tls.crt -noout -ext subjectAltName
```

Key fields:

- `notBefore`: if not yet reached, clients may reject.
- `notAfter`: once expired, HTTPS validation fails.
- SAN: must accurately cover the hostname clients access.
- Issuer and chain: must form a valid trust path.
- Serial/fingerprint: useful to verify the **exact certificate version** served by the controller.

### 6.2. Verify that the private key matches the leaf certificate

No need to print the private key to the terminal. Compare the hash of the **public key** extracted from the certificate against the public key derived from the private key:

```bash
openssl x509 -in tls.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in tls.key -pubout -outform DER \
  | openssl dgst -sha256
```

Both digests must match. If the private key has a passphrase, reading it may prompt interactively; many ingress controllers require unencrypted key formats they can load directly, so do not assume passphrase-protected keys work everywhere.

**Do not** reuse the same key pair across multiple environments without strong security rationale and dedicated key management. Prefer separate private keys per service/environment whenever feasible.

### 6.3. Proper certificate chain order

Typical Secret file structure:

```text
-----BEGIN CERTIFICATE-----
...leaf certificate...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
...intermediate CA...
-----END CERTIFICATE-----
```

Leaf first, intermediate after. Follow CA and controller guidelines; the root certificate is normally omitted from the chain served by the server.

Chain errors can cause situations where Chrome on one laptop works due to a cached intermediate while an HTTP client inside a container fails trust validation. Test across **multiple clients/trust stores** if serving diverse clients.

### 6.4. Read fingerprint to compare certificates before/after rollout

```bash
openssl x509 -in tls.crt -noout -fingerprint -sha256
```

After updating the Secret, query the public endpoint with `openssl s_client` to fetch the served leaf certificate and compare fingerprints, avoiding confusing "new file on disk" with "new cert served by proxy."

Do not rely on serial number alone to infer trust status; a certificate can have a new serial while still having a broken SAN/chain.

---

## 7. How does `networking.k8s.io/v1` Ingress configure HTTPS?

An Ingress with host/path rules and TLS:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-edge
  namespace: tls-edge-lab
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.example.test
      secretName: demo-tls
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
```

**What to analyze:**

- `ingressClassName: nginx` selects an IngressClass named `nginx`. Actual names depend on the cluster; do not assume every controller uses that name.
- `tls.hosts` specifies the hostname requiring the corresponding certificate.
- `tls.secretName` names the TLS Secret in namespace `tls-edge-lab`.
- `rules.host` specifies the host for HTTP routing after termination.
- `pathType: Prefix` and `/` enable path routing.
- The backend is **Service `demo-web`, port 80**, not a Pod IP or containerPort called directly by clients.

### 7.1. Ingress is an API object, not a self-running proxy

Creating an Ingress does not automatically create:

- An Ingress controller.
- A public LoadBalancer IP.
- DNS records.
- A valid TLS certificate.
- Firewall rules for port 443.
- Backend Services and Ready Pods.

There must be a controller supporting the chosen IngressClass, authorized to read required resources, and wired into public/private edge infrastructure.

### 7.2. TLS hostname and routing hostname

Align them cleanly:

```text
Client URL:        https://app.example.test
TLS SNI:           app.example.test
Certificate SAN:   app.example.test
Ingress tls.host:  app.example.test
Ingress rule.host: app.example.test
DNS record:        points to ingress endpoint
```

If the certificate SAN matches yet `rules.host` differs, the TLS handshake may succeed while the HTTP request gets 404/default backend.

If `rules.host` matches yet the TLS Secret holds a cert with the wrong SAN, internal controller routing may look fine while trusted HTTPS clients reject the connection **before** receiving any HTTP response.

### 7.3. Does `spec.tls` automatically enable HTTP → HTTPS redirect?

**Not as a universal Ingress API contract.** HTTP-to-HTTPS redirect depends on controller defaults, annotations, or configured policies.

Do not treat an `ingress-nginx` annotation as universal across all Ingress controllers. If all public HTTP must redirect to HTTPS:

1. Check how your controller implements redirects.
2. Check any exception needed for ACME HTTP-01 challenges.
3. Test that `http://` returns the right redirect code/`Location`.
4. Test that `https://` has a valid cert and healthy backend.
5. Evaluate HSTS separately, avoiding turning it on too early when rollback might be needed.

### 7.4. Is `kubectl get ingress ADDRESS` proof of TLS?

No. The `ADDRESS` column reflects endpoint information updated by the controller, which may be blank while LB provisioning is pending or if the provider does not write status. Even when an IP appears, it **does not prove** the certificate is right.

When troubleshooting, inspect both:

```bash
kubectl -n tls-edge-lab get ingress demo-edge -o wide
kubectl -n tls-edge-lab describe ingress demo-edge
kubectl -n tls-edge-lab get secret demo-tls
```

and make a real HTTPS connection to the DNS or published edge address.

---

## 8. Controller, IngressClass, and external LoadBalancer

### 8.1. A cluster may run multiple ingress controllers

For example:

```text
IngressClass public-web   → public-facing controller
IngressClass private-web  → internal controller
```

The exact same host rule, Secret, and Service may be handled differently depending on controller implementation, class parameters, cloud LB type, or network policies.

Inspect classes:

```bash
kubectl get ingressclasses
kubectl describe ingressclass CLASS_NAME
```

Do not guess an IngressClass name like `nginx`, `traefik`, or `alb`. Verify the exact name, controller identifier, and policies supported by the platform team.

### 8.2. Cloud load balancers may terminate TLS at a different layer

If a cloud LB owns the certificate, an in-cluster Secret may not be the source of the externally served certificate. Possible models:

| Architecture | Certificate seen by Internet clients | Where renewal happens |
| --- | --- | --- |
| L4 LB forwards TCP:443 to ingress TLS proxy | Ingress controller Secret/cert store | Kubernetes/cert-manager/ingress owner |
| L7 cloud LB terminates TLS | Cloud LB certificate | Cloud certificate manager or cloud operator |
| Cloud LB terminates then re-encrypts to ingress | Cloud LB cert at edge | Cloud LB **and** ingress cert (two cycles) |
| Gateway controller provisions managed LB | Depends on GatewayClass implementation | Either Secret or provider certificate store |
| TLS passthrough to application | Certificate on backend application | App/backend certificate lifecycle |

**Critical ownership takeaway:** Map the actual traffic path and explicitly state **which certificate the client verifies**. If a dashboard shows "cert-manager Ready" inside the cluster while the certificate served by the cloud LB has expired, external users still face an outage.

### 8.3. Permissions to read TLS Secrets

A controller needs permission to access certificate Secrets under the deployed model. Never grant cluster-wide `list/watch secrets` to arbitrary applications just to "use HTTPS."

Distinguish:

- Ingress controller's ServiceAccount/RBAC.
- App team's permission to create/edit Secrets in their namespace.
- cert-manager's permission to update Secrets managed by a Certificate.
- Cloud IAM if certificates live outside the cluster.

Check controller logs when Secret lookups fail; never disable RBAC to mask configuration errors.

---

## 9. Gateway API: GatewayClass, Gateway, and HTTPRoute

Gateway API separates roles more cleanly than classic Ingress:

```text
GatewayClass    → implementation/controller type
Gateway         → listeners, addresses, TLS certificates
HTTPRoute       → hostnames, match rules, backendRefs
Service         → backend endpoint abstraction
```

In an organization:

- **Platform team** can manage GatewayClass and Gateway listeners.
- **App/service teams** can manage HTTPRoutes attaching to permitted listeners.
- **Certificate/PKI owner** manages TLS Secrets or certificate stores.
- **Network team** manages DNS, LBs, and firewalls.

Depending on design, one team may wear multiple hats, yet the permission contract should still be explicit.

### 9.1. Gateway HTTPS listener terminates TLS

Example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: tls-edge-lab
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: https
      hostname: app.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - group: ""
            kind: Secret
            name: demo-tls
      allowedRoutes:
        namespaces:
          from: Same
```

**Do not apply `REPLACE_WITH_GATEWAY_CLASS` literally**: it is a placeholder and must be replaced with a valid GatewayClass from `kubectl get gatewayclasses`.

Key points:

- `protocol: HTTPS` and `tls.mode: Terminate` instruct the listener to handle HTTPS termination per Gateway API.
- `certificateRefs` points to the Secret holding the certificate/key.
- `hostname` defines the domain served by the listener.
- `allowedRoutes.namespaces.from: Same` restricts attached Routes to the same namespace as the Gateway.
- Gateway requires an actual installed controller/GatewayClass supporting those specific features.

### 9.2. HTTPRoute forwards traffic to a Service

Example Route in the same namespace:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-https-route
  namespace: tls-edge-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: https
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
```

Relationship:

```text
Client --HTTPS--> Gateway listener :443
                    |
                    | TLS termination using demo-tls
                    v
                 HTTPRoute
                    |
                    | HTTP path/host routing
                    v
                 Service demo-web:80
                    |
                    v
                 nginx Pod
```

Do not copy `tls.secretName` into HTTPRoute: **the certificate belongs to the Gateway listener**, while HTTPRoute describes HTTP routing in this standard model.

### 9.3. Gateway API CRDs/controllers are not installed by default

You can check:

```bash
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes'
kubectl get gatewayclasses
```

If CRDs or a compatible GatewayClass controller are missing, Gateway/HTTPRoute manifests will be rejected by the API or never reconciled. Do not install CRDs/controllers onto a shared cluster solely for a lab without approval.

### 9.4. Conditions to inspect

Gateway API typically exposes conditions on Gateway and Route:

```bash
kubectl -n tls-edge-lab get gateway demo-gateway -o yaml
kubectl -n tls-edge-lab get httproute demo-https-route -o yaml

kubectl -n tls-edge-lab describe gateway demo-gateway
kubectl -n tls-edge-lab describe httproute demo-https-route
```

Look for conditions such as `Accepted`, `Programmed`, and `ResolvedRefs` depending on resource type, controller, and version. **A Route with `Accepted=True` does not by itself prove the certificate/chain on the public endpoint is valid.**

---

## 10. Namespace boundaries in Gateway and Secret

### 10.1. Gateway certificateRef and HTTPRoute backendRef are two distinct relationships

| Relationship | Which namespaces can be involved? | What to verify |
| --- | --- | --- |
| Gateway listener → TLS Secret | Usually in Gateway's namespace | Reference policy, namespace field, API/implementation support |
| HTTPRoute → Gateway | Route can be in another namespace if Gateway allows | `allowedRoutes` and status conditions |
| HTTPRoute → backend Service | Default backend is same namespace as Route | Cross-namespace reference rules, ReferenceGrant when needed |
| Ingress → TLS Secret | Secret in same namespace as Ingress | `spec.tls[].secretName` |
| Ingress → backend Service | Service in same namespace as Ingress per standard API | Actual Service name/port |

### 10.2. Do not assume `allowedRoutes` grants permission to read Secrets

Configuration:

```yaml
allowedRoutes:
  namespaces:
    from: All
```

governs **Route attachment**, not blanket permission to pull certificate Secrets from every namespace.

Gateway API defines **cross-namespace reference** rules, including `ReferenceGrant` where supported by the API/implementation. Before attempting cross-namespace Secrets, verify the exact reference type, feature support, permissions, and required ReferenceGrant for your running version. For lessons/labs, keeping Gateway, Route, and Secret in the **same namespace** is the simplest, lowest-risk option.

### 10.3. Do not copy one private key into every namespace indiscriminately

When many apps share a wildcard domain certificate, copying the `tls.key` Secret across dozens of namespaces widens the exposure blast radius.

Options to evaluate:

- A shared Gateway where the platform team manages the certificate in one place and Routes attach by policy.
- Per-hostname/app certificates per namespace.
- Platform-controlled Secret distribution with auditing and synchronized rotation if required by architecture.
- Managed certificates at the cloud edge if supported by the GatewayClass.

Balance **private key risk** against team autonomy and domain delegation; never share a wildcard certificate widely simply for convenience.

---

## 11. Hands-on lab: prerequisites and safety limits

> **Lab environment:** Namespace `tls-edge-lab`, simulated domain `app.example.test`, a **self-signed test-only** certificate, and one NGINX Deployment/Service. The Ingress branch needs an Ingress controller; the Gateway branch needs a Gateway API controller. No public DNS or public CA certificates required. Commands act only on a test cluster and never modify global ingress/controller/CNI settings.

### 11.1. Check context

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

If context points to production, **do not run the lab**. Creating/deleting Namespaces/Secrets/Ingresses requires privileges and could affect a shared LB if a wrong host is used.

### 11.2. Check RBAC

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create secrets -n tls-edge-lab
kubectl auth can-i create deployments.apps -n tls-edge-lab
kubectl auth can-i create services -n tls-edge-lab
kubectl auth can-i create ingresses.networking.k8s.io -n tls-edge-lab

kubectl auth can-i get ingressclasses
kubectl auth can-i get gatewayclasses.gateway.networking.k8s.io
```

Note that `can-i` verifies authorization only, not admission policies, resource quotas, image pulls, or controller availability.

### 11.3. Identify the controller before starting the lab

For Ingress:

```bash
kubectl get ingressclasses
```

For Gateway API:

```bash
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes'
kubectl get gatewayclasses
```

If only an Ingress controller exists, complete the **Ingress branch** first. If only Gateway API exists, use the **Gateway branch**. If neither exists, study the YAML and run appropriate `--dry-run=client` checks, **without claiming end-to-end HTTPS verification**.

### 11.4. Create a dedicated namespace

```bash
kubectl create namespace tls-edge-lab

kubectl get namespace tls-edge-lab
```

If the namespace already exists and its owner is unknown, do not delete/overwrite it. Pick another approved test namespace and update it consistently across all manifests.

### 11.5. Tools on your workstation

- `kubectl` configured for the lab cluster.
- `openssl` to generate/inspect certificates.
- `curl` to verify HTTPS, DNS/SNI, and trust.
- A text editor for YAML files.
- Permission to port-forward to controller/service if needed.

The shell examples below use **Bash on Linux/macOS**; certificate generation commands, line-continuation `\`, and Base64 tools may differ on Windows PowerShell. Never store test certificates/keys in publicly synced folders.

---

## 12. Creating a self-signed certificate for the lab domain

### 12.1. Why use `app.example.test`?

`.test` is reserved for testing, not a domain for which you can obtain a public certificate from an ACME CA like Let's Encrypt in a typical lab.

Self-signed certificates **have no default trust chain to a public CA**. We will instruct `curl` to trust the specific certificate via `--cacert` so TLS validation remains active during the exercise.

### 12.2. Generate key and certificate with SAN

Inside a private local lab folder (never a shared source repo):

```bash
umask 077

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout tls.key \
  -out tls.crt \
  -days 7 \
  -subj "/CN=app.example.test" \
  -addext "subjectAltName=DNS:app.example.test"
```

This command requires OpenSSL support for `-addext`. On older versions, use an OpenSSL config file specifying SAN or upgrade OpenSSL per policy.

**Limits:** This generates a 2048-bit RSA private key **without a passphrase, strictly for lab use**. `umask 077` restricts file permissions where supported by the shell/OS. Never put `tls.key` in repositories, tickets, logs, or shared locations. Never use this self-signed certificate on production domains.

### 12.3. Inspect the certificate

```bash
openssl x509 -in tls.crt -noout -subject -issuer -dates

openssl x509 -in tls.crt -noout -ext subjectAltName

openssl x509 -in tls.crt -noout -fingerprint -sha256
```

Expected:

```text
Subject: CN=app.example.test
SAN: DNS:app.example.test
Issuer: same self-signed certificate
Validity: roughly 7 days from creation time
```

These values are illustrative; inspect your actual OpenSSL output. Clock skew on client/server machines can affect validity checks.

### 12.4. Create the TLS Secret directly

```bash
kubectl -n tls-edge-lab create secret tls demo-tls \
  --cert=tls.crt \
  --key=tls.key
```

Inspect metadata and type without printing full secret material:

```bash
kubectl -n tls-edge-lab get secret demo-tls \
  -o custom-columns='NAME:.metadata.name,TYPE:.type'

kubectl -n tls-edge-lab describe secret demo-tls
```

**Never run `kubectl get secret demo-tls -o yaml` and paste into chat**: output includes Base64-encoded `data.tls.key` that anyone can decode. Later examples inspecting the certificate extract only `tls.crt` (public cert data), never `tls.key`.

### 12.5. A Secret alone does not serve HTTPS yet

After creating the Secret, you still lack:

- An Ingress/Gateway listener referencing `demo-tls`.
- A controller picking up that config.
- A reachable edge address/port 443.
- DNS/host routing to the backend.
- A Ready backend Service/Pod.

In TLS termination, the Secret is only **credential material for the controller to load**, not an HTTPS server itself.

---

## 13. Deploying an internal HTTP app and TLS Ingress

### 13.1. File `ingress-tls-demo.yaml`

Full manifest with NGINX Deployment, ClusterIP Service, and Ingress. **Replace `ingressClassName` with your verified name** if the cluster does not use `nginx`.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: tls-edge-lab
  labels:
    app: demo-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: tls-edge-lab
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-edge
  namespace: tls-edge-lab
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - app.example.test
      secretName: demo-tls
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
```

**Dependencies:**

- The NGINX image must be pullable and allowed to start by admission policies.
- `ingressClassName: nginx` must match an IngressClass handled by a controller.
- The controller must expose an HTTPS listener to your test source.
- The private key/certificate in `demo-tls` must reside in the Ingress's namespace.
- Avoid creating two Ingresses/HTTPRoutes with conflicting hosts/paths on the same controller and assuming deterministic outcomes.

### 13.2. Validate the manifest

```bash
kubectl apply --dry-run=client -f ingress-tls-demo.yaml

kubectl apply --dry-run=server -f ingress-tls-demo.yaml
```

If the cluster lacks IngressClass `nginx` or policy blocks the image/ingress host, adjust per platform team guidance. Server dry-run checks API/admission only; **it does not guarantee the controller will serve TLS properly**.

### 13.3. Deploy

```bash
kubectl apply -f ingress-tls-demo.yaml

kubectl -n tls-edge-lab rollout status deployment/demo-web \
  --timeout=180s

kubectl -n tls-edge-lab get deployments,pods,services,ingresses -o wide

kubectl -n tls-edge-lab describe ingress demo-edge
```

Wait for backend Pods to become Ready. If `ADDRESS` stays empty or the controller does not reconcile the Ingress, check the IngressClass/controller endpoint rather than blindly editing the Secret.

### 13.4. Check Endpoints

```bash
kubectl -n tls-edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web -o wide

kubectl -n tls-edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web -o yaml
```

If the Service lacks Ready backends, TLS may still complete its handshake while requests return `502/503`, timeouts, or error pages. Fix readiness, Pods, Service selector/port, and CNI/NetworkPolicy based on evidence.

### 13.5. Mistaking Service port for container port

Ingress backend:

```yaml
service:
  name: demo-web
  port:
    number: 80
```

points to **Service port 80**. That Service forwards to Pod `targetPort: http`, corresponding to container port 80.

If a backend app uses port 8080, Ingress does not necessarily need 8080; simply ensure Service `port` and `targetPort` are mapped properly.

---

## 14. Verifying real TLS and separating failure layers

### 14.1. Testing through a reachable public or private LB endpoint

If the ingress/controller exposes a real IPv4 reachable from your machine, replace `REACHABLE_INGRESS_IP`:

```bash
curl --cacert tls.crt \
  --resolve app.example.test:443:REACHABLE_INGRESS_IP \
  https://app.example.test/
```

When the self-signed certificate has the right SAN and the controller serves that certificate, `--cacert tls.crt` lets `curl` verify the cert against your provided trust anchor.

**Never** use `-k`/`--insecure` as proof that production TLS passes requirements. It disables certificate validation, masking hostname mismatches, expired/unknown CAs, and MITM attacks.

### 14.2. No public LB? Port-forward to the Ingress controller service

If the cluster has a controller Service you are allowed to port-forward—for example a typical `ingress-nginx` deployment:

```bash
kubectl -n ingress-nginx port-forward \
  service/ingress-nginx-controller 8443:443
```

In another terminal:

```bash
curl --cacert tls.crt \
  --resolve app.example.test:8443:127.0.0.1 \
  https://app.example.test:8443/
```

`--resolve` preserves SNI/hostname `app.example.test` even though TCP flows over localhost port 8443. **`ingress-nginx` and `ingress-nginx-controller` are examples only**; use the actual authorized Service in your cluster.

If `curl` goes through a corporate proxy, check proxy env vars and how it handles `--resolve` so you don't hit the wrong endpoint. Never disable corporate proxy protections in production just to run a test.

### 14.3. Inspect the certificate served by the endpoint using OpenSSL

Against a reachable endpoint:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -showcerts </dev/null
```

Check:

- Leaf certificate subject/SAN.
- Certificate chain sent by the server.
- Negotiated cipher/protocol if printed.
- Verify return code/trust status, noting the client needs an appropriate CA/trust store.
- Whether it is serving a default/self-signed controller cert instead.

With supporting OpenSSL versions, verify the hostname directly:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -CAfile tls.crt </dev/null
```

`-servername` is critical: omitting SNI can return a default certificate and mislead your diagnosis.

### 14.4. Inspect the served leaf certificate without reading the private key

If you connect to a live HTTPS endpoint and want to inspect the leaf:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -fingerprint -sha256
```

This extracts the first leaf certificate from the PEM stream. Distinguish viewing what the server presents from full trust validation; seeing subject/dates **does not** prove the chain is valid. Continue running full curl/openssl trust verification.

### 14.5. Results and interpretation

| Outcome | TLS OK? | HTTP/backend OK? | Next check |
| --- | --- | --- | --- |
| `curl` verifies, HTTP `200` | Yes for tested client/trust | Yes for this request | Check access logs/SLOs for stability |
| Certificate SAN mismatch | No | Not yet at trusted HTTP | Secret/host/SNI/edge cert |
| Self-signed cert without CA supplied | Client does not trust | Backend may still be healthy | Expected behavior for lab certs |
| Certificate expired | No | Backend may still be healthy | Renewal/rotation/clock |
| TLS OK yet HTTP `404` | Yes | Host/path routing mismatch | Ingress rules/HTTPRoute |
| TLS OK yet `502/503` | Yes | Backend error or no endpoints | Service/EndpointSlice/Pod readiness |
| TCP timeout | Indeterminate | Indeterminate | DNS/LB/firewall/port/controller |
| TLS handshake error | No | Not yet at backend HTTP | Listener, SNI, cipher/protocol, cert/key |
| Cloud LB cert returned instead of Secret | TLS may exist, wrong endpoint owner | Depends | Identify the first termination point |

**Important:** A single `200` does not replace checking expiry/renewal, chain trust, HTTP→HTTPS redirects, HSTS policy, auth, and availability over time.

## 15. Certificate lifecycle: from issuance to rotation

An HTTPS certificate is not a "create once and forget" resource. It has a **start date, expiration date, private key, and operational dependencies**.

```mermaid
flowchart LR
    DOMAIN["Domain & DNS control"] --> REQUEST["Generate CSR/key and request CA"]
    REQUEST --> VALIDATE["CA validates domain control"]
    VALIDATE --> ISSUE["CA issues certificate"]
    ISSUE --> STORE["Store in Secret or cloud certificate store"]
    STORE --> PROGRAM["Ingress/Gateway/LB loads certificate"]
    PROGRAM --> VERIFY["Client verifies HTTPS, SAN, chain, validity"]
    VERIFY --> MONITOR["Monitor expiry and renewal state"]
    MONITOR --> RENEW["Renew + rotate key per policy"]
    RENEW --> STORE
```

Milestones to track:

| Milestone | Typical actor/component | Evidence |
| --- | --- | --- |
| Domain registration/admin | Domain/DNS owner | DNS zone, domain management access |
| Certificate approval | PKI/security or CA automation | Policy, Issuer/CA account |
| Key generation | Cert manager, PKI tool, or cloud CA | Public key, key ID, protection process |
| Domain validation | ACME CA/PKI | Completed DNS/HTTP challenge |
| Certificate issuance | CA/Issuer | Leaf cert, SAN, chain, `notAfter` |
| Storage/distribution | Secret controller or cloud cert store | Secret metadata/cert fingerprint |
| Loading/serving | Ingress/Gateway/LB runtime | Actual certificate seen by clients |
| Renewal | cert-manager/cloud renewal/ops | New cert before expiry, events/metrics |
| Emergency rotation | Security/platform/app owner | New key, new cert, revoke old key if possible |
| Audit | Ops and security teams | Logs, change records, alerts, test results |

### 15.1. Renewing a certificate vs. restarting a Deployment

Renewal means **reissuing a valid certificate**, sometimes keeping the key or, per policy, generating a new key. Restarting a Deployment only recreates app Pods—it never causes a CA to issue a certificate.

If the certificate lives on a Cloud LB, restarting backend NGINX does not fix the LB's certificate.

If the certificate lives in a cert-manager-managed Secret, annotating the Deployment will not fix a `Certificate` stuck at `Ready=False` due to failing DNS-01 validation.

### 15.2. Reasons a certificate may need replacement before expiry

- Suspected private key compromise.
- Wrong SAN or new domain needed.
- CA changes its chain or client trust policies change.
- Domain ownership transfers.
- Algorithm/key size no longer meets security policy.
- Certificate revoked or issuer incident.
- Endpoint/multi-cluster architecture changes requiring credential separation.

Thus certificate workflows must support **event-driven rotation**, not just running before `notAfter`.

### 15.3. "Many days remaining" does not guarantee the renewal pipeline works

A certificate might still have three weeks left, yet:

- DNS validation records were altered.
- DNS provider API tokens lost permissions.
- The ACME account was deactivated.
- HTTP-01 challenges can no longer reach the controller.
- Cert-manager stopped running.
- Secret sync to an edge LB broke.
- Client trust stores stopped trusting the new chain.

Therefore, alongside expiration alerts, monitor the **issuance/renewal controller state and the live served certificate**.

---

## 16. `cert-manager`: automated issuance and renewal in Kubernetes

`cert-manager` is a widely used open-source controller/addon for automating certificates in Kubernetes. It is **not a mandatory preinstalled component** on every cluster.

Typical objects:

| Resource | Scope | Role |
| --- | --- | --- |
| `Issuer` | Namespace | Configures a certificate issuer scoped to one namespace |
| `ClusterIssuer` | Cluster | Cluster-wide issuer managed under policy |
| `Certificate` | Namespace | Declares DNS identities, target Secret, `issuerRef`, and cert policies |
| `CertificateRequest` | Namespace | Requests issuance of a specific certificate |
| `Order` | Namespace (typically ACME) | Represents an ACME order request |
| `Challenge` | Namespace (typically ACME) | State of HTTP-01/DNS-01 domain validation |
| `Secret` | Namespace | Stores issued cert/key written by controller |

cert-manager uses **CRDs**, reconciliation, and Secrets. Exact resource names, status/metrics, and supported fields depend on the installed version.

### 16.1. Flow from Certificate to Secret

```text
Certificate spec:
  dnsNames: ["app.your-owned-domain.example"]
  secretName: app-public-tls
  issuerRef: approved-issuer

cert-manager:
  checks existing Secret, expiry, and policy
    ↓
  creates/requests CertificateRequest
    ↓
  issuer runs CA/ACME workflow
    ↓
  receives certificate, validates requirements
    ↓
  writes/rotates Secret app-public-tls
    ↓
  Ingress/Gateway controller reads new Secret
    ↓
  external client verifies served certificate
```

The Kubernetes API **does not execute this flow automatically** just from creating a `kubernetes.io/tls` Secret. A certificate controller and governed issuer are required.

### 16.2. Ownership differences: Issuer vs. ClusterIssuer

- `Issuer`: convenient when a team/namespace is granted its own certificate authority credentials.
- `ClusterIssuer`: shared in a controlled manner across namespaces, suiting platform-managed CA accounts and centralized policy.

Allowing namespaces to reference a ClusterIssuer must be governed by policy/admission/RBAC rather than relying solely on the ClusterIssuer name existing. Issuing public certs for any domain must still honor domain ownership.

### 16.3. Avoid two controllers owning the same Secret

If cert-manager manages:

```yaml
spec:
  secretName: app-public-tls
```

do not let another pipeline periodically run `kubectl create secret tls ...` to overwrite that Secret. Two independent writers can ping-pong the certificate, breaking rollouts and audits.

Pick **one source of truth for the certificate**—such as `Certificate` + Issuer, cloud certificate store, or manual PKI workflow—and document the update path.

### 16.4. Certificate Ready does not prove the public endpoint is right

`Certificate.status.conditions` showing `Ready=True` means the controller satisfied the resource conditions it manages.

**Still verify:**

1. The Secret contains the expected leaf/chain.
2. The Ingress/Gateway listener references the right Secret.
3. The controller reconciled/reloaded it.
4. Any upstream external LB (if terminating TLS) uses the right certificate.
5. External clients via real DNS verify SAN, chain, and expiry.

This is an **end-to-end** check, not a single-resource check.

---

## 17. ACME: how HTTP-01 and DNS-01 differ

**ACME (Automatic Certificate Management Environment)** is a protocol used by many CAs to automatically prove domain control before issuing certificates.

### 17.1. HTTP-01

With HTTP-01, the CA requires a challenge token accessible over HTTP at a special path on the domain, typically:

```text
http://app.your-owned-domain.example/.well-known/acme-challenge/<TOKEN>
```

Practical conditions:

- Managed domain with public DNS/route pointing to the challenge-handling endpoint.
- CA must reach the challenge over **TCP port 80** per protocol.
- Ingress/controller/router must route the challenge path to the solver.
- No WAF/auth/wrong redirect may block or alter token verification.
- Conflict avoidance when running multiple ingress controllers/Gateway implementations.

HTTP-01 **cannot** issue wildcard certificates via ACME under typical public CA rules. For wildcards, use DNS-01 if the CA supports it and you control the DNS.

### 17.2. DNS-01

With DNS-01, the CA checks a TXT record at a name such as:

```text
_acme-challenge.app.your-owned-domain.example
```

Depending on configuration and CA requirements, the solver creates or instructs creating the TXT record and waits for authoritative DNS to serve that value.

Advantages:

- Works for wildcard certificates.
- Does not require exposing port 80 HTTP challenges on the application.
- Usable when HTTP services run privately while domain ownership can still be validated per CA policy.

Risks:

- DNS provider credentials can modify records—high-sensitivity permissions.
- TTL/caching/delegation, split-horizon DNS, and propagation add delay.
- Stale TXT records or failed cleanup by the solver can break issuance.
- CAA DNS records and CA policies can block issuance.
- Public CAs will not issue certificates for `.test` lab domains you do not own.

### 17.3. Comparison

| Question | HTTP-01 | DNS-01 |
| --- | --- | --- |
| What does the CA verify? | Token fetched over HTTP challenge path | DNS TXT record |
| Needs public HTTP port open? | Typically yes, CA must reach it | Not required for validation |
| Wildcard public certificates | Not suitable | Can be suitable |
| Depends on ingress routing | Yes | Usually no |
| Depends on DNS API credentials | Not necessarily | Usually yes when automated |
| Common failure points | Port 80, DNS A/AAAA, redirects, path, WAF | DNS delegation, API permissions, propagation |
| Fits internal-only endpoints | Difficult if CA cannot hit HTTP endpoint | Possible when controlling public DNS and permitted by policy |

### 17.4. Never "debug" by hammering a production CA

Public CAs enforce **rate limits** and anti-abuse controls. When designing/testing ACME:

- Use the staging ACME endpoint if the CA offers one.
- Test challenges on domains owned by your organization.
- Fix DNS/HTTP errors before retrying repeatedly.
- Switch to the production issuer only after validating the flow.
- Ensure GitOps loops cannot endlessly recreate Certificate resources.

Staging CA certificates are **not publicly trusted by browsers**; that is expected, not a Kubernetes bug.

---

## 18. `Certificate` CRD example and verification workflow

### 18.1. Reference manifest intentionally not applied immediately

Example **only for clusters with cert-manager installed** and an Issuer approved by the platform team:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: app-public-certificate
  namespace: tls-edge-lab
spec:
  secretName: app-public-tls
  dnsNames:
    - app.your-owned-domain.example
  issuerRef:
    name: approved-issuer
    kind: Issuer
  privateKey:
    rotationPolicy: Always
  renewBefore: 240h
```

**Required placeholder replacement:** `app.your-owned-domain.example` is illustrative; public CAs only issue certs for domains you control per issuance policy. `approved-issuer` must exist **in the namespace** if `kind: Issuer`, or change to `kind: ClusterIssuer` if the organization provides an approved ClusterIssuer.

`renewBefore: 240h` is **10 days** before expiration, an illustrative policy only; pick a duration matching actual certificate lifetimes and controller/issuer limits. Do not hardcode a large threshold if a CA issues short-lived certs.

`privateKey.rotationPolicy: Always` expresses the intent to rotate the private key across issuances per cert-manager version. Evaluate impacts on clients/key pinning and verify your controller's behavior.

### 18.2. Pre-apply checks

```bash
kubectl api-resources | grep -i certificate

kubectl -n tls-edge-lab get issuers
kubectl get clusterissuers

kubectl -n tls-edge-lab get certificate
```

If `Issuer`/`Certificate` reports `unknown resource type`, cert-manager/CRDs may not be installed; do not arbitrarily change `apiVersion` to force it through.

Once an issuer and owned domain are ready, validate:

```bash
kubectl apply --dry-run=server -f certificate.yaml
```

Run `kubectl apply -f certificate.yaml` only in environments authorized to issue certificates; even a test YAML can trigger real issuance, CA rate limits, or DNS edits.

### 18.3. Observing issuance and renewal

```bash
kubectl -n tls-edge-lab get certificates
kubectl -n tls-edge-lab describe certificate app-public-certificate

kubectl -n tls-edge-lab get certificaterequests
kubectl -n tls-edge-lab get orders
kubectl -n tls-edge-lab get challenges

kubectl -n tls-edge-lab get events \
  --sort-by=.lastTimestamp
```

`Orders` and `Challenges` appear in ACME flows, not necessarily in Vault/internal CA issuers. Exact resource names and Events vary by version/controller.

Inspect status:

- `Ready` condition, reason/message.
- `notBefore`, `notAfter`, and renewal timing when reported.
- `issuerRef` and Secret name.
- CertificateRequest/Order/Challenge reasons and states.
- DNS API permission, propagation, or HTTP-01 routing errors.

Never debug renewal failures by printing the private key from the Secret.

### 18.4. Ingress-shim annotations are a convenience, not immutable config

Some cert-manager setups support an ingress-shim that creates Certificates from annotations like:

```yaml
metadata:
  annotations:
    cert-manager.io/issuer: approved-issuer
```

Behavior depends on addon flags, ingress-shim settings, namespace, and permissions. If a team already manages explicit `Certificate` resources, avoid adding annotations that generate duplicate Certificates targeting the same Secret or fighting over ownership.

**Principle:** Maintain one reviewed source config, one certificate owner, and a clear verification process for the Secret and endpoint.

---

## 19. Gateway API lab replacing the Ingress branch

This section reuses the `demo-web` Service, `demo-tls` Secret, and `tls-edge-lab` namespace from the earlier lab. Apply only if Gateway API CRDs, an approved GatewayClass/implementation, and resource permissions exist.

**Do not** configure both Ingress and Gateway on the same public listener/hostname unless you know how they interact on the LB/controller. For comparison, use a separate lab environment or delete **only the lab Ingress `demo-edge`** before testing the equivalent Gateway.

### 19.1. Manifest `gateway-tls-demo.yaml`

Replace `REPLACE_WITH_GATEWAY_CLASS` with a real class name:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: tls-edge-lab
spec:
  gatewayClassName: REPLACE_WITH_GATEWAY_CLASS
  listeners:
    - name: https
      hostname: app.example.test
      protocol: HTTPS
      port: 443
      tls:
        mode: Terminate
        certificateRefs:
          - group: ""
            kind: Secret
            name: demo-tls
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-https-route
  namespace: tls-edge-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: https
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
```

### 19.2. Validate and apply

```bash
kubectl get gatewayclasses
kubectl apply --dry-run=server -f gateway-tls-demo.yaml
kubectl apply -f gateway-tls-demo.yaml

kubectl -n tls-edge-lab get gateways,httproutes

kubectl -n tls-edge-lab describe gateway demo-gateway
kubectl -n tls-edge-lab describe httproute demo-https-route
```

Inspect Gateway/HTTPRoute conditions and Gateway status addresses (if published by the controller). Having a Gateway object does not prove the listener is Programmed or clients can reach port 443.

### 19.3. Verify with the self-signed lab certificate

Once the controller exposes a reachable HTTPS endpoint, run:

```bash
curl --cacert tls.crt \
  --resolve app.example.test:443:REACHABLE_GATEWAY_IP \
  https://app.example.test/
```

If the controller implements the Gateway listener behind another cloud LB doing TLS termination, clients may see the cloud edge certificate instead. Check controller architecture before assuming Secret `demo-tls` is being served.

### 19.4. Responsibility layers

| Resource | What changes? | Who typically manages it? |
| --- | --- | --- |
| GatewayClass | Controller/implementation type | Platform team |
| Gateway | Listener, hostname, TLS Secret ref, route permissions | Platform or delegated edge team |
| HTTPRoute | Host/path/rules and backend Service | App team |
| Secret | Leaf certificate/chain/private key | PKI/cert-manager/platform |
| Service + Deployment | Backend availability | App team |
| DNS/LB | Public/private address and reachability | Network/cloud platform |

Gateway API helps separate ownership, yet **does not automatically enforce team splits**. Real roles must be enforced via RBAC, policies, and processes.

---

## 20. Controlled manual TLS Secret rotation workflow

If an organization lacks cert-manager or uses an internal PKI issuing certificates manually, Secret rotation may be manual. This is sensitive because private keys are handled.

### 20.1. Before rotating

1. Confirm the **actual termination point** and certificate source.
2. Confirm updating this Secret won't be overwritten by cert-manager/GitOps writers.
3. Prepare the new certificate with valid SAN, chain, and key.
4. Check `notBefore/notAfter`, key match, issuer trust, and protocol policies.
5. Record old and new certificate fingerprints without logging private keys.
6. Verify whether the controller hot-reloads Secrets or needs a restart/rollout.
7. Schedule a change window, external HTTPS check, and recovery plan.
8. If the old key is suspected compromised, never treat rolling back to the old key as a safe default.

### 20.2. Update a lab Secret via `kubectl`-generated manifest

With two verified **new** files `renewed.crt` and `renewed.key`:

```bash
kubectl -n tls-edge-lab create secret tls demo-tls \
  --cert=renewed.crt \
  --key=renewed.key \
  --dry-run=client -o yaml \
  | kubectl apply -f -
```

This pipes certificate/key data directly into `kubectl apply` **without intentionally printing Secret YAML to the screen**. Still, shell history, debug logging, terminal recordings, CI tracing, and log pipelines must be configured not to capture secret material.

In production, use your organization's approved Secret management/rotation tooling; this example illustrates the direct mechanism.

### 20.3. After applying, verify three layers

```text
Layer 1: Does the Secret object hold the new leaf?
Layer 2: Did the Ingress/Gateway controller load the new cert?
Layer 3: Do clients over real DNS/LB see the new cert and verify it?
```

Read metadata:

```bash
kubectl -n tls-edge-lab get secret demo-tls \
  -o custom-columns='NAME:.metadata.name,TYPE:.type,RESOURCE_VERSION:.metadata.resourceVersion'
```

To read only the **public certificate** from the Secret (never the key), on Bash/Linux:

```bash
kubectl -n tls-edge-lab get secret demo-tls \
  -o jsonpath='{.data.tls\.crt}' \
  | base64 --decode \
  | openssl x509 -noout -subject -dates -fingerprint -sha256
```

Compare this fingerprint against the leaf certificate served by the endpoint:

```bash
openssl s_client \
  -connect REACHABLE_INGRESS_IP:443 \
  -servername app.example.test \
  -showcerts </dev/null 2>/dev/null \
  | openssl x509 -noout -fingerprint -sha256 -dates
```

**If the Secret is updated yet the public endpoint serves the old cert**, investigate controller reload, Ingress/Gateway refs, cloud LB cert store, and cache/LB propagation—do not keep issuing endless new certificates.

### 20.4. Do controllers automatically reload certificates?

Many ingress/Gateway controllers watch/reconcile Secrets and update TLS config without restarting app Pods. However:

- Reload latency varies.
- Some controllers do not watch cross-namespace Secrets or disallowed references.
- Some controllers push config snapshots, use external certificate stores, or manage cloud LBs.
- When a Secret is invalid, a controller may keep using the old cert or fall back to a default cert depending on design.

Therefore, **never claim every controller hot-reloads every Secret**. Check exact docs/version behavior and confirm with an endpoint probe.

### 20.5. Should you delete and recreate a Secret with the same name?

Avoid unless specified in a runbook:

- While the Secret is absent, the controller may fall back to a default cert or drop the listener.
- Ingress/Gateway conditions may flip to error states.
- Cert-manager/GitOps may overwrite from stale sources.
- Deletion erases history and creates brief outage risk.

It is generally safer to update the Secret conditionally or create a new versioned Secret and switch listener references under controlled rollout.

---

## 21. Automated renewal still needs monitoring and SLOs

### 21.1. Four monitoring signal groups

| Group | Signal | Why needed |
| --- | --- | --- |
| **Validity** | Days/seconds until `notAfter`, abnormal `notBefore` | Detects certificates nearing expiry or not yet valid |
| **Issuance/renewal** | Certificate conditions, CertificateRequest, Order/Challenge errors | Detects failing CA/DNS/challenges/credentials |
| **Distribution** | Secret version/fingerprint and controller reload status | Detects when the edge hasn't loaded a new cert |
| **Synthetic external HTTPS** | DNS, TCP 443, SAN, chain, issuer, HTTP health per hostname | Verifies real client experience |

Alerting only on `Certificate Ready=False` misses cases where a cloud LB serves a different certificate or clients fail hostname validation.

### 21.2. Alert thresholds depend on certificate lifetime

Example operational policy:

- **Early warning:** fewer than ~21 days remaining for standard longer-lived certificates.
- **Urgent alert:** fewer than ~7 days remaining if past the expected renewal window.
- **Critical incident:** certificate expired or client verification failing.

These are **example thresholds**, not rigid standards. If a certificate is valid for only a few days, thresholds and cadences must scale accordingly. Set alerts based on **lifetime percentage, CA/DNS recovery time, and operational needs**.

### 21.3. Checking expiration from a certificate file

OpenSSL can check whether a certificate remains valid beyond a given number of seconds, e.g., 14 days:

```bash
openssl x509 -in tls.crt -checkend 1209600 -noout
```

Normally exits 0 if the certificate **will not expire in the next 1,209,600 seconds**; non-zero otherwise. In the lab, a self-signed cert created with `-days 7` fails the 14-day check—**as expected**.

### 21.4. Useful cert-manager metrics

Some cert-manager deployments expose metrics such as expiration timestamps and controller reconciliation errors. If Prometheus scrapes them, alerts can use metrics like:

```text
certmanager_certificate_expiration_timestamp_seconds
```

Metric names/labels and configuration vary by version; **do not assume Prometheus/cert-manager is installed on every cluster**. Beyond controller metrics, external synthetic TLS probes are still required.

### 21.5. Synthetic probes must use the real hostname/SNI

An `openssl s_client` check without `-servername` may observe a default certificate instead of the app's domain certificate.

An HTTPS check using `curl -k` can return `200` even when the certificate has the wrong SAN or has expired.

A check hitting an IP directly may miss the virtual host.

Therefore, external probes must:

1. Use the real hostname accessed by customers.
2. Send proper SNI.
3. Verify chain/hostname/validity against customer trust stores.
4. Check HTTP response/service SLO after the handshake.
5. Run from appropriate external network vantage points when public/private paths differ.

---

## 22. Ownership and renewal responsibility: who actually does what?

**Never assume "Kubernetes renews it automatically."** Kubernetes Secrets/Ingresses/Gateways are API resources, not CA service contracts.

Example responsibility split:

| Activity | Application team | Platform/Kubernetes | Security/PKI | Network/DNS/Cloud |
| --- | --- | --- | --- | --- |
| Choose hostname and backend route | **Business owner** | Assists with routing policy | Compliance review | Provisions DNS |
| Manage IngressClass/GatewayClass/controller | Coordinates | **Primary owner** | Reviews trust/permissions | LB integration |
| Define certificate SANs | Proposes needed domains | Helps configure listener | Approves policy | Confirms DNS ownership |
| Issuer/ACME/CA account | Does not provision outside policy | Operates controller/issuer | **Governs CA/key policy** | DNS API/HTTP challenge permissions |
| Store and protect TLS Secret | Access per role only | RBAC, encryption-at-rest, backups | Key/cipher rules | When LB uses cloud cert store |
| Automated renewal | Verifies app/route | **Owns automation and health** if cluster-managed | Monitors policy/CA incidents | Ensures DNS/CA reachability |
| Certificate on cloud LB | Verifies endpoint | Coordinates with controller | Policy | **Cloud cert/LB owner** |
| Expiry/renewal alerts | Receives app domain alerts | Checks controller/Secret | Escalates CA/key errors | Investigates DNS/LB |
| External HTTPS verification | Verifies app behavior | Synthetic monitors/ingress logs | Cert validation policy | Network path/DNS |
| Emergency key compromise | Mitigates business risk | Rotates/deploys Secret/LB cert | **Incident lead per policy** | DNS/CA/cloud revoke/replace |

This table is a **responsibility template**, not a replacement for your organization's RACI or org chart. A small team may cover multiple roles, yet at minimum you must record **one owner receiving expiration alerts and one owner authorized to execute rotation**.

### 22.1. Handoff checklist when transferring an Ingress/Gateway

Document clearly:

- List of domains/SANs and business owner.
- DNS zone owner, record target, TTL, and public/private zone.
- Termination point: Cloud LB, Gateway/Ingress, backend, or multi-hop.
- Certificate source: cert-manager `Certificate`, cloud cert store, manual PKI.
- CA/issuer, expiry policy, and private key rotation policy.
- Secret namespace/name or cloud cert identifier (never include keys in docs).
- Controller/GatewayClass/IngressClass owner.
- Renewal automation and dependencies such as DNS API credentials or port 80 HTTP-01.
- Alert thresholds, primary/secondary on-call, and escalation.
- How to verify external HTTPS/cert fingerprint.
- Emergency rotation runbook and rollback rules when keys are uncompromised.
- Upgrade/rollback path when controller/ACME policies change.

Never hand off with just a `kubectl get ingress` snippet; it omits DNS/CA/cloud LB and expiration details.

---

## 23. Upstream TLS, mutual TLS, and security boundaries

### 23.1. Downstream TLS vs. upstream TLS

In proxy terminology:

- **Downstream:** Client → proxy/edge.
- **Upstream:** Proxy/edge → backend.

If a client calls `https://app.example.test` and the proxy terminates TLS, downstream is encrypted. Upstream **may be HTTP** unless backend TLS is explicitly enabled.

Example:

```text
Browser --HTTPS--> Gateway --HTTP--> Service demo-web:80
```

HTTPRoute YAML `backendRefs` `port: 80` **does not by itself decide** whether upstream connections use TLS if implementation policies intervene; check exact protocol/backend TLS configs.

### 23.2. Backend TLS and validation

A proper backend TLS policy typically requires:

1. Target HTTPS port.
2. Expected server certificate hostname to verify.
3. Allowed CA roots/trust anchors.
4. Upstream SNI if needed.
5. Health check logic and timeouts for TLS handshakes.
6. Handling backend certificate rotation.
7. Monitoring **backend** certificate expiration separately from edge certificates.

If backend certificates are issued by an internal CA, configure the proxy to trust that CA per policy. **Do not disable upstream certificate verification by default** and claim authenticated end-to-end encryption.

### 23.3. Gateway API `BackendTLSPolicy`

Gateway API provides a policy mechanism for TLS connections to backends, such as `BackendTLSPolicy` in supporting versions and implementations.

It is **not** equivalent to:

- Gateway listener `certificateRef`.
- Automatic backend certificate issuance.
- Automatic mTLS.
- Guaranteed uniform support across all Gateway controllers.

Before configuring, confirm API version/schema and Gateway controller compatibility. If unsupported by your implementation, use the vendor/provider's official upstream TLS solution rather than copying annotations from another controller.

### 23.4. Mutual TLS (mTLS)

mTLS requires **both sides** to verify each other's certificates. Different models:

| Model | Who verifies client certificate? | Who owns CA/client credentials? |
| --- | --- | --- |
| Browser/API client → ingress mTLS | Ingress/Gateway endpoint | Edge trust policy and client PKI |
| Gateway → backend mTLS | Backend verifies Gateway client cert; Gateway verifies backend cert | Platform/service PKI, proxy config |
| Service mesh mTLS | Sidecars/nodes/mesh dataplane | Mesh CA and workload identities |
| TLS passthrough mTLS | Backend directly | Application/backend PKI |

mTLS is not automatically enabled just because a server TLS Secret contains `tls.crt/tls.key`. It requires trust roots, client certificates, certificate auth policies, and **two-sided** rotation.

### 23.5. HSTS, redirects, and minimum TLS version

Common hardening controls include:

- HTTP → HTTPS redirect.
- TLS 1.2/1.3 per client compatibility and security policy.
- Appropriate cipher suites/curves.
- HSTS with a carefully chosen `max-age`.
- Rejecting weak protocols/ciphers.
- Monitoring certificate trust/expiry.
- NetworkPolicy, WAF, auth, and rate limiting per security architecture.

**Do not enable HSTS `includeSubDomains` or `preload` on real domains just for learning**: clients/browsers cache long-lived policies, making HTTP rollback difficult or impossible during the policy window.

---

## 24. Secret management, RBAC, GitOps, and key-leak prevention

### 24.1. Private keys in Secrets still need full protection

Kubernetes Secrets are not "secure by default everywhere." Enforce:

- Least-privilege RBAC for Secrets and namespaces.
- Encryption at rest for Secrets in etcd per policy.
- Access control over cluster backups and audit logs.
- Restricted `exec`, debug, and host access to controller Pods.
- No logging of `.data.tls.key` fields.
- Never place private keys in Git, image layers, crash reports, or tickets.
- Immediate rotation under incident plans upon suspected compromise.
- Separating non-sensitive certificates from private keys when sharing diagnostic info.

### 24.2. `kubectl describe secret` vs. `get -o yaml`

`kubectl describe secret` typically displays type and key byte sizes without printing secret payloads. Still, security policies should govern metadata read access and command logging.

`kubectl get secret -o yaml` outputs Base64 `data`, which is trivially decoded into the key. Never paste raw output into chat channels or build logs when asking for help.

### 24.3. GitOps does not mean committing plaintext private keys

You may store a **Certificate manifest** in Git:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: app-public-certificate
spec:
  secretName: app-public-tls
  dnsNames:
    - app.your-owned-domain.example
  issuerRef:
    name: approved-issuer
    kind: Issuer
```

However, the Secret generated by cert-manager contains the private key and should not be stored as plaintext/Base64 Secret YAML in regular Git. If using SealedSecrets, SOPS, or secret operators, follow dedicated key, access, audit, and rotation procedures.

### 24.4. Secret read permissions for Gateway controllers

If a GatewayClass/Gateway controller needs a certificate Secret:

- Grant only the necessary permissions and references.
- Check namespace policy/ReferenceGrant if cross-namespace and supported by the implementation.
- Avoid unnecessary cluster-wide Secret permissions.
- Audit controller identity and Secret access where supported.
- Ensure Secret rotation isn't overwritten by another controller.

Never switch `allowedRoutes.from: All` thinking it authorizes cross-namespace certificate Secrets; those are two completely separate mechanisms.

### 24.5. Wildcard certificates carry a large blast radius

A private key for `*.example.com` can authenticate many hostnames under that domain. If leaked, its impact exceeds that of a single-app key.

Prefer:

- Scoping SANs/wildcards to actual needs.
- Not sharing the same wildcard key across dev/staging/prod without justification and controls.
- Minimizing the number of controllers/namespaces holding the same key.
- Maintaining emergency rotation and a certificate inventory.
- Scoping DNS-01 solver tokens away from write access across all DNS zones whenever possible.

---

## 25. Layer-by-layer troubleshooting: from DNS to backend

### 25.1. Symptom matrix

| Symptom | Layer to inspect | Evidence/hints |
| --- | --- | --- |
| DNS fails to resolve domain | DNS/public-private zone | `dig`/`nslookup`, CNAME/A/AAAA, DNS owner |
| TCP port 443 times out | LB/firewall/network | Address, listener, security groups, routes |
| Ingress has no endpoint | Controller/LB reconciliation | IngressClass, controller logs, ADDRESS/status |
| Gateway `Accepted=False` | Gateway API config | GatewayClass, listener, conditions |
| HTTPRoute `ResolvedRefs=False` | References/backend | Service name/port, namespace, ReferenceGrant |
| TLS returns default certificate | SNI/Secret/controller | Proper SNI, listener hostname, cert ref, reload |
| Certificate hostname mismatch | SAN/SNI | URL hostname, leaf SAN, `--servername` |
| Certificate expired | Lifecycle | `notAfter`, renewal owner, edge fingerprint |
| Certificate not yet valid | Time/clock | `notBefore`, NTP, issuance timing |
| Unknown issuer/chain error | CA/trust/chain | Intermediate certificates, client trust store |
| Secret missing | Namespace/name | Ingress/Gateway ref and Secret existence |
| Secret wrong type/keys | Secret contents | `kubernetes.io/tls`, `tls.crt`, `tls.key` |
| Key does not match cert | TLS material | Compare public key digests, controller logs |
| TLS handshake protocol/cipher failure | TLS policy | Client/server versions, cipher suites |
| HTTPS verifies yet HTTP `404` | HTTP host/path routing | Ingress rules/HTTPRoute hostnames/matches |
| HTTPS verifies yet `502/503` | Service/backend | EndpointSlice, Pod readiness, `targetPort` |
| cert-manager `Ready=False` | Issuer/validation | CertificateRequest, Order/Challenge, Events |
| HTTP-01 stuck pending | Challenge reachability | DNS, port 80, solver ingress class, redirect/WAF |
| DNS-01 stuck pending | DNS permission/propagation | TXT record, credentials, delegation, CAA |
| Secret updated, endpoint serves old cert | Reload or different LB termination | Secret fingerprint vs. public endpoint |
| Client mTLS rejected | Trust/client cert policy | Client cert, CA roots, SAN/EKU/expiry |
| Upstream TLS failure | Gateway → backend | Backend SNI, CA validation, port, policy |

### 25.2. Standard diagnostic command set

```bash
kubectl config current-context

kubectl -n tls-edge-lab get secret demo-tls
kubectl -n tls-edge-lab get ingress demo-edge -o yaml
kubectl -n tls-edge-lab describe ingress demo-edge

kubectl -n tls-edge-lab get service demo-web
kubectl -n tls-edge-lab get pods -l app=demo-web -o wide
kubectl -n tls-edge-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web

kubectl -n tls-edge-lab get events \
  --sort-by=.lastTimestamp
```

If using Gateway:

```bash
kubectl -n tls-edge-lab get gateway,httproute
kubectl -n tls-edge-lab describe gateway demo-gateway
kubectl -n tls-edge-lab describe httproute demo-https-route
```

If using cert-manager:

```bash
kubectl -n tls-edge-lab get certificate,certificaterequest

kubectl -n tls-edge-lab describe certificate app-public-certificate

kubectl -n tls-edge-lab get orders,challenges
```

Query only resources that exist in the cluster and that you are authorized to read; never install tools onto production just to run diagnostics.

### 25.3. Decision tree

```mermaid
flowchart TD
    A["Client HTTPS access fails"] --> B{"Are DNS and TCP:443 reachable?"}
    B -->|No| C["DNS, LB address, firewall, routing"]
    B -->|Yes| D{"Does TLS certificate verification succeed?"}
    D -->|No| E["SNI, SAN, expiry, chain, Secret, edge cert store"]
    D -->|Yes| F{"HTTP status?"}
    F -->|"404 / wrong host"| G["Ingress rule / HTTPRoute host/path"]
    F -->|"502 / 503"| H["Service selector, EndpointSlice, Pod readiness"]
    F -->|"200 but app error"| I["App logs, auth, application SLO"]
    E --> J{"Secret updated, edge still old?"}
    J -->|Yes| K["Controller reload, wrong ref, cloud LB termination"]
    J -->|No| L["Issuer/ACME workflow and certificate contents"]
```

### 25.4. Inspect TLS errors from a real client perspective

A server can serve the wrong certificate while the HTTP backend is completely healthy. Outputs like:

```text
curl: SSL certificate problem: certificate has expired
curl: SSL: no alternative certificate subject name matches...
```

are symptom examples. Exact error text varies by curl/OpenSSL/browser/OS.

**Never "fix" a hostname mismatch by adding `-k` to production clients.** Issue a certificate with the right SAN, fix DNS/SNI, or fix controller binding.

### 25.5. Gateway condition True yet requests still fail

A Gateway/HTTPRoute condition `Accepted=True` may show only that **the controller accepted the configuration**. If the LB is unprovisioned, DNS points to the wrong IP, or a certificate at another edge layer expired, clients still fail.

When debugging Gateway, separate:

- API reference resolution.
- Listener programmed and address assignment.
- Route attachment/hostname matching.
- Actual Service endpoints.
- External networking and certificate verification.

Do not stop investigating at a single `True`.

---

## 26. Real-world incidents and response runbooks

### 26.1. Scenario A — Ingress TLS Secret missing

**Symptom:** Ingress created, controller logs lookup failure for `demo-tls` or serves a default certificate.

**Common causes:** Secret in another namespace, typo in name, not yet issued, or deleted.

**Steps:**

```bash
kubectl -n tls-edge-lab get ingress demo-edge \
  -o jsonpath='{.spec.tls[0].secretName}{"\n"}'

kubectl -n tls-edge-lab get secret demo-tls
```

Verify Secret `type`, keys, and controller permissions; never copy a Secret from a production namespace into a lab namespace.

### 26.2. Scenario B — Certificate renewed, yet customers still see expired

**Symptom:** `Certificate.status.Ready=True`, Secret holds the new cert, yet external `openssl s_client` still returns the old leaf.

**Priority checks:**

1. Which LB does real DNS point to?
2. Does TLS terminate at the cloud LB or ingress/Gateway?
3. Which Secret does the Ingress/Gateway listener reference?
4. Is the controller reconciling/watching the new Secret?
5. Does the LB have multiple replicas/regions serving different certificates?
6. Is an upstream proxy/CDN holding its own certificate?

**Do not keep creating manual CertificateRequests** before confirming whether the edge uses that Secret.

### 26.3. Scenario C — ACME HTTP-01 fails validation

Possible causes:

- Domain does not point to the right external endpoint.
- Port 80 blocked by firewall/WAF.
- Solver IngressClass is not handled by a controller.
- Redirect/rewrite prevents `/.well-known/acme-challenge/` from returning expected content.
- IPv6 AAAA record points to a different endpoint.
- DNS not yet propagated or CDN alters response.

Inspect Challenge Events, public resolvers, and external HTTP path via permitted tools. Never disable all WAF/authorization in production permanently to get a cert; configure a minimal exception for the challenge path if needed.

### 26.4. Scenario D — DNS-01 stuck pending

Check:

- Do the solver's DNS API credentials have proper scope/permissions?
- In which authoritative zone was the TXT record actually created?
- Is delegation/CNAME to the challenge zone right?
- TTL/propagation and split-horizon DNS.
- Do CAA records permit the CA to issue?
- Are concurrent orders colliding on TXT tokens for the same name?
- What error and retry window does the ACME server report?

**Never share DNS provider tokens** in chat/logs when asking for help. If a token is suspected leaked, rotate credentials per incident response.

### 26.5. Scenario E — One hostname returns the default certificate

Possible causes:

- SNI does not match listener host.
- Secret ref has wrong namespace/name.
- Controller hasn't loaded the Secret yet.
- Hostname missing from certificate SAN.
- Cloud LB or CDN terminates upstream of the proxy.
- Multiple Ingresses/Routes share host/path causing conflict per controller policy.

Always test with `-servername app.example.test` or `curl --resolve` using the exact hostname, then compare fingerprints between the endpoint and Secret.

### 26.6. Scenario F — Suspected private key compromise

This is a **security incident**, not a routine renewal:

1. Trigger incident response, determine the scope of the exposed key.
2. Stop ongoing exposure in repos, logs, backups, or overly broad permissions.
3. Issue a new certificate with a **new private key** from a trusted source.
4. Deploy across all relevant termination points (Ingress, Gateway, LB, app).
5. Verify all clients see the new cert and HTTPS works.
6. Revoke the old certificate if supported by CA/workflow; understand client revocation/OCSP/CRL limits.
7. Audit everywhere the shared key was used; rotate DNS/provider tokens if affected.
8. Document root cause and harden secret distribution/rotation.

**Never roll back to a suspected compromised private key** just to restore service quickly without incident lead approval.

### 26.7. Scenario G — Downstream TLS is fine, yet plaintext upstream fails audit policy

An audit requires encryption in transit from edge to backend. Currently Ingress terminates HTTPS and forwards HTTP to the Service.

Remediation:

- Map the exact trust boundary and real traffic path.
- Issue trusted backend certificates.
- Configure upstream HTTPS + CA/SNI validation using controller-supported mechanisms.
- Consider mTLS/service mesh if policy mandates workload identity.
- Verify latency, health checks, and certificate renewal for **both hops**.
- Never claim compliance merely because the browser shows a padlock.

---

## 27. Certificate release/rollback strategy and GitOps

### 27.1. Safe release plan

Before releasing:

- New certificate issued with matching SAN/chain/key.
- `notBefore` has arrived and client clocks are within tolerance.
- Controller/LB loads the new cert without falling back to a default cert.
- DNS points to the right endpoint and can be pre-tested via `--resolve`.
- Ingress/Gateway listeners, HTTPRoutes, and backend Services have no conflicts.
- Rollback plan ready if the new cert fails and **the old key was not compromised**.
- External synthetic tests and alerts prepared.

During release:

1. Apply Certificate/Secret/managed cloud cert via approved source.
2. Wait for issuer/Secret update and verify fingerprint.
3. Observe controller reconciliation/conditions.
4. Test HTTPS with the exact hostname across endpoints/regions as needed.
5. Test HTTP host/path, Service endpoint, and application.
6. Verify browser/API client trust in target environments.
7. Record the active cert fingerprint and expiration date.
8. Monitor post-release; never stop at `kubectl apply succeeded`.

### 27.2. When is certificate rollback reasonable?

If a new certificate has a wrong SAN or chain, the old cert is still valid, its private key is uncompromised, and organizational policy allows, reverting to the **previous certificate version** can mitigate impact temporarily.

If the old key was compromised or the old cert expired/was revoked, rolling back creates greater risk. In that case **fail forward** with a safe new certificate, coordinating with PKI/security.

Rolling back a certificate **never** fixes wrong DNS, HTTPRoute, backend TLS, or app authorization.

### 27.3. Avoid drift between Git and Secret controllers

GitOps can manage `Ingress`, `Gateway`, `HTTPRoute`, and `Certificate` YAML. The Secret created by cert-manager is a **runtime-managed artifact**.

If a GitOps pipeline also applies an old Secret from the repository, it can overwrite a renewed certificate. Configure explicit ownership/exclusions so:

```text
GitOps → desired Certificate + Ingress/Gateway
cert-manager → desired TLS Secret data
controller → runtime listener
```

Never have two sources competing to write `data.tls.key`/`tls.crt`.

### 27.4. Test the lifecycle before real expiration

A system with a valid certificate today may still fail to renew next month. In staging/controlled environments:

- Verify issuer credentials and domain challenges.
- Verify alerts/metrics for approaching expiry.
- Test renewal via controller-supported workflows rather than hammering production issuance.
- Test key rotation and Secret distribution.
- Verify external endpoints present the new certificate.
- Verify rollback/fail-forward runbooks and that on-call engineers have execution permissions.

---

## 28. Production checklist: issuance, renewal, and TLS safety

### 28.1. Before enabling HTTPS

| Item | Verification |
| --- | --- |
| Domain | Clear owner, valid DNS, SAN covers hostname |
| Certificate | Trusted CA, complete chain, key matches, valid `notBefore/notAfter` |
| Private key | Not in Git/logs, stored safely in Secret/store, least-privilege RBAC |
| Termination | Explicitly documented: Cloud LB, Ingress, Gateway, or application |
| Controller | Right and healthy IngressClass/GatewayClass/implementation |
| Namespace | Ingress/Secret in same namespace; Gateway reference policy valid |
| Backend | Valid Service port/EndpointSlice/Pod readiness |
| TLS policy | Protocols/ciphers match policy and client compatibility |
| HTTP redirect | Configured, HTTP/HTTPS tested, ACME challenges unblocked |
| Upstream security | Defined HTTP vs. HTTPS to Pod, trust boundary, and mTLS if needed |
| Certificate source | Single owner: cert-manager/cloud/manual PKI |
| Renewal | Working issuer/ACME workflow/credentials, automated plan |
| Monitoring | Expiry + issuance errors + edge served cert + synthetic TLS |
| Incident | Key-rotation runbook, revoke/fail-forward, on-call owner |
| Rollback | Rollback conditions and key-compromise risks evaluated |

### 28.2. During rollout

```text
1. Confirm DNS/route target and certificate owner
2. Check Certificate/Secret metadata, SAN, chain, notAfter
3. Check Ingress/Gateway refs and controller conditions
4. Wait for controller/LB to load certificate
5. Test HTTPS with exact hostname/SNI and trust validation
6. Test HTTP route to Service/backend
7. Compare served edge certificate fingerprint against expected
8. Verify redirect/HSTS/mTLS/upstream security if required
9. Record change evidence, alerting, and new expiration date
```

### 28.3. In ongoing operations

- Monitor expiry continuously, not just before releases.
- Monitor cert-manager/issuer or cloud certificate renewal status.
- Verify externally over context-appropriate public/private DNS.
- Keep owner and escalation contacts current.
- Rotate DNS/CA credentials and leaf private keys per policy.
- Test certificate replacement plans for key compromise or CA trust changes.
- Never enable `--insecure` in apps to "resolve" CA errors.
- Avoid copying the same wildcard private key widely.
- Audit multi-termination setups after topology changes.
- Manage backend/server cert renewals too when using re-encryption/mTLS.

---

## 29. Self-assessment questions

**1. What is TLS termination?**  
The point where a TLS session ends so a proxy/server can decrypt and inspect traffic. Afterward it may forward plaintext HTTP or open a new TLS session upstream.

**2. Does `Ingress.spec.tls[].secretName` automatically request a certificate from a CA?**  
No. It references an existing TLS Secret; issuance/renewal requires cert-manager, cloud PKI, or an equivalent workflow.

**3. Which keys are in a standard TLS Secret?**  
`tls.crt` holds the certificate/chain, `tls.key` holds the private key, and the Secret usually has `type: kubernetes.io/tls`.

**4. Why is Base64 encoding of `tls.key` not considered security?**  
Because anyone able to read the Base64 bytes can trivially decode them back into the private key.

**5. Are Host header and SNI the same thing?**  
No. SNI is sent during the TLS handshake to select a certificate; `Host`/`:authority` is used for HTTP routing after termination.

**6. Is a certificate for `api.example.com` automatically valid for `admin.example.com`?**  
No, unless the SAN covers that hostname under matching rules.

**7. Does `*.example.com` cover `example.com`?**  
Usually no. A single-level wildcard does not automatically cover the apex domain or multi-level subdomains.

**8. Does TLS at the ingress automatically encrypt traffic to the Pod?**  
No. Backends may receive plaintext HTTP; re-encryption requires explicit upstream TLS configuration.

**9. What is `IngressClass` used for?**  
Selecting the controller/implementation that handles an Ingress per cluster contract.

**10. Which Gateway API resource references the certificate Secret for HTTPS termination?**  
Typically the `Gateway` listener's `tls.certificateRefs`, not `HTTPRoute` in the standard model.

**11. Does `allowedRoutes.namespaces.from: Same` grant cross-namespace Secret permissions?**  
No. It controls Route attachment scope; certificate references have separate rules/permissions.

**12. What conditions does HTTP-01 require?**  
The CA must reach the HTTP challenge over the right hostname/path/port, with working DNS and solver routing.

**13. Can DNS-01 be used for wildcard certificates?**  
Yes, if the CA/solver supports it and DNS validation succeeds; DNS provider credentials must be protected.

**14. Why not use a public CA for `app.example.test` in the lab?**  
It is a reserved test domain not owned publicly by the learner; use self-signed/local trust instead.

**15. Does `Certificate Ready=True` prove an external LB is serving the new cert?**  
No. You must check the actual listener/LB with hostname/SNI/fingerprint and trust validation.

**16. The Secret is updated yet clients see the old cert; where should you look?**  
Actual termination point, controller reload, Secret reference, DNS/CDN/cloud LB, and endpoint fingerprint.

**17. Can `curl -k` be used to prove HTTPS is secure?**  
No. `-k` skips certificate verification, hiding many TLS security errors.

**18. When a private key is suspected leaked, should you roll back to the old key?**  
Not by default; follow incident response, generate a new key, issue a new cert, and revoke the old key if appropriate.

**19. How does mTLS differ from standard TLS server authentication?**  
mTLS requires both client and server to validate each other's certificates against trust policies.

**20. Does `BackendTLSPolicy` replace the certificate on a Gateway listener?**  
No. It relates to upstream TLS connections in supporting implementations, distinct from the listener's downstream certificate.

**21. Why might an Ingress return HTTP 503 after TLS verification succeeds?**  
The backend Service may have no Ready EndpointSlice, or Pod/port/network fails; TLS succeeded at the earlier layer.

**22. If you only run `kubectl get secret`, what is still unverified?**  
Whether the controller loaded the cert, which cert the LB serves, and whether hostname/trust chain are valid for clients.

**23. Who is responsible for certificate renewal?**  
Whoever is assigned ownership: platform/cert-manager, cloud LB team, PKI, or app team. Kubernetes does not manage all of it automatically.

**24. Can one wildcard TLS Secret be shared across every namespace?**  
Requires reviewing security/namespace references/secret distribution; copying keys widely enlarges the leak blast radius.

**25. Should HSTS with `preload` be turned on immediately on a production domain while testing HTTPS?**  
No. Long-lived caching makes rollback difficult; carefully evaluate all subdomains and HTTPS readiness first.

---

## 30. Conclusion, summary table, and lab cleanup

### 30.1. Summary table

| Concept | Key takeaway |
| --- | --- |
| TLS termination | Decryption point for TLS; does not auto-encrypt downstream hops |
| SNI | Domain sent by client during TLS handshake to pick cert |
| SAN | Hostnames the certificate is allowed to authenticate |
| `tls.crt` | Leaf certificate and required intermediate chain |
| `tls.key` | Private key requiring RBAC/secret protection |
| Ingress TLS | `spec.tls.hosts`, `secretName`, IngressClass, and HTTP rules |
| Gateway HTTPS | Listener `protocol: HTTPS`, `tls.certificateRefs` + HTTPRoute |
| Cloud LB termination | Client-visible cert may live in a cloud store outside the cluster |
| TLS passthrough | Backend keeps TLS session and private key; L7 edge does not decrypt HTTP |
| Re-encryption | Proxy terminates client TLS then opens new TLS to backend |
| cert-manager | Addon automating Certificate/Issuer/Secret; not present by default |
| ACME HTTP-01 | Domain validation via HTTP challenge |
| ACME DNS-01 | Domain validation via TXT record; works for wildcards |
| Renewal | Issuing new cert and delivering it to the right termination point |
| Rotation | Replacing certificate and optionally private key per policy |
| External verification | Verify hostname, SNI, SAN, chain, expiry, actual served cert |
| Ownership | Specific team/role owns issuance, reload, monitoring, and incidents |
| Secret security | Base64 is not security; never put private keys in Git/logs |
| Troubleshooting | Layer by layer: DNS → LB/TCP → TLS → host/path → Service → Pod |

### 30.2. Clean up lab resources

First verify context and all resources in the namespace:

```bash
kubectl config current-context

kubectl -n tls-edge-lab get deployments,services,ingresses
kubectl -n tls-edge-lab get gateways,httproutes
kubectl -n tls-edge-lab get secrets
```

If Gateway API CRDs are absent, `get gateways,httproutes` may report missing resource types; skip uninstalled resource types.

Delete **only known lab objects** if keeping the namespace:

```bash
kubectl -n tls-edge-lab delete ingress demo-edge \
  --ignore-not-found

kubectl -n tls-edge-lab delete deployment demo-web \
  --ignore-not-found

kubectl -n tls-edge-lab delete service demo-web \
  --ignore-not-found

kubectl -n tls-edge-lab delete secret demo-tls \
  --ignore-not-found
```

If Gateway was created, delete Gateway and HTTPRoute **matching the cluster's API version/permissions**:

```bash
kubectl -n tls-edge-lab delete httproute demo-https-route \
  --ignore-not-found

kubectl -n tls-edge-lab delete gateway demo-gateway \
  --ignore-not-found
```

If Certificate `app-public-certificate` was created in a cert-manager lab, **check owner and Secret lifecycle** before deleting. Certificates may trigger controller cleanup or resource changes, so never delete real application certificates casually.

If the namespace **belongs solely to this lab** and holds no one else's resources:

```bash
kubectl delete namespace tls-edge-lab
```

Never delete shared/production namespaces. Deleting a Kubernetes Secret also **does not guarantee all copies of the private key in backups, cloud cert stores, or external systems are purged**. Manage/delete `tls.key` on your workstation per organizational key-retention policy; never upload keys when asking for support.

### 30.3. Decision workflow for production TLS deployment

```text
1. Draw exact client → DNS/CDN/LB → Gateway/Ingress → Service → Pod
2. Identify each TLS terminate, passthrough, or re-encrypt point
3. Assign certificate/private key owner for each TLS session
4. Verify SAN, chain, validity, trust roots, and backend TLS policy
5. Choose issuance source: cert-manager, cloud managed cert, or official PKI
6. Set up issuance/ACME DNS/HTTP validation, Secret ownership, RBAC
7. Review Ingress/Gateway listeners, Route/backend refs, and DNS
8. Verify from real clients with proper SNI/hostname, never -k
9. Monitor expiry, renewal failures, served certificate, and app SLOs
10. Test rotation, fail-forward, key-compromise response, and ownership handoff
```

**Conclusion:** In Kubernetes, a secure HTTPS Ingress/Gateway requires a **clearly designed TLS path**, certificates with valid SAN/chain/expiry, and protected private keys. `Secret` only stores TLS material; `Ingress` and `Gateway` only reference/configure listeners; **the controller or cloud LB actually serves HTTPS**. Renewal does not happen automatically just from creating a Secret: it requires cert-manager, a cloud certificate service, or a PKI workflow with a clear owner, failure monitoring, and tested rotation. The final criterion is always that **clients on real network paths verify the new certificate over the right hostname/SNI and the application continues meeting its SLO**.

### References

- [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — Ingress, TLS, and controller requirements.
- [Kubernetes Ingress API](https://kubernetes.io/docs/reference/kubernetes-api/service-resources/ingress-v1/) — `Ingress.spec.tls`, `rules`, and backend service.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — TLS Secret type, key fields, and security.
- [Kubernetes Gateway API](https://gateway-api.sigs.k8s.io/) — GatewayClass, Gateway, Routes, and TLS listeners.
- [Gateway API TLS Guide](https://gateway-api.sigs.k8s.io/guides/tls/) — Terminate/passthrough and certificate references.
- [Gateway API HTTP Routing](https://gateway-api.sigs.k8s.io/guides/http-routing/) — HTTPRoute host/path/backend refs.
- [cert-manager Documentation](https://cert-manager.io/docs/) — Issuers, Certificates, and automation.
- [cert-manager Certificate Resource](https://cert-manager.io/docs/usage/certificate/) — Certificate spec, renewal, and Secret ownership.
- [cert-manager ACME Configuration](https://cert-manager.io/docs/configuration/acme/) — ACME issuers, HTTP-01/DNS-01 solvers.
- [Let's Encrypt Challenge Types](https://letsencrypt.org/docs/challenge-types/) — HTTP-01 and DNS-01.
- [RFC 8555 — ACME](https://www.rfc-editor.org/rfc/rfc8555) — Automatic Certificate Management Environment.
- [RFC 6066 — TLS SNI](https://www.rfc-editor.org/rfc/rfc6066) — Server Name Indication.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — Modern TLS version.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Permissions for TLS Secrets and controllers.
