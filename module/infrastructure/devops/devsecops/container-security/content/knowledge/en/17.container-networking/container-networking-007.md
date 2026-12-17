# Encrypting Connections and Mutual Authentication Between Services

> **Chapter:** Container Networking  
> **Lesson:** Encrypting Connections and Mutual Authentication Between Services  
> **Scope:** `DEVSECOPS_CONTAINER_SECURITY` — securing containers from build, image scanning, SBOM, registry, and secrets through workload runtime. This lesson focuses on **securing service-to-service communication** in Docker/Kubernetes: TLS security, mutual authentication (mTLS), workload identity, access authorization, certificate operations, and proving connections are genuinely protected.

## 1. Why Does an Internal Container Network Still Need Encryption and Authentication?

Suppose service `checkout` calls `orders`, while `orders` queries `inventory` and sends data to `payments`. Components may run across different Pods, nodes, or clusters. Traffic "inside the cluster" is not safe by default: nodes, containers, or network components can be compromised; misconfigured routing/proxies can send requests to the wrong destination; old certificates can leak; or a Pod in the same namespace can probe sensitive APIs.

A connection must answer **four independent questions**:

1. **Channel confidentiality & integrity:** Is content encrypted and integrity-protected across the network segments requiring protection?
2. **Server authentication:** Is the client sure it is talking to the intended destination service rather than an impersonator?
3. **Client authentication:** Does the server know which workload is making the request, rather than relying solely on source IP?
4. **Authorization:** Even after identity is verified, is that workload **permitted** to perform the requested operation?

Properly configured TLS usually satisfies (1) and (2). **Mutual TLS (mTLS)** adds cryptographic client identity proof for (3). **AuthorizationPolicy/RBAC/ACLs and application rules** address (4). Never equate "has mTLS" with "every client with a certificate is allowed to call every API".

### Learning Objectives

Upon completing this lesson, learners can:

- Distinguish one-way TLS, mTLS, network-layer encryption via IPsec/WireGuard, NetworkPolicy, and HTTPS via gateway.
- Explain certificate chains, trust roots, SAN, EKU, SNI, CA, validity periods, private keys, and identity policies.
- Identify where encryption begins and ends for app TLS, ingress/gateway, sidecar service mesh, and CNI encryption.
- Design workload identities and least-privilege authorization for service-to-service calls.
- Generate CAs and certificates **strictly in a lab environment**, test mTLS connections with OpenSSL, and verify cases that must be rejected.
- Configure a Kubernetes Pod serving mTLS with Nginx, call it with `curl` via Service DNS, and verify missing-client-certificate failures.
- Build workflows for certificate issuance/rotation, logging, misconfiguration detection, and private key compromise response.

**Prerequisites:** familiarity with Pods, Services, namespaces, internal DNS, NetworkPolicy, and basic Linux/Docker/Kubernetes. Lab A requires OpenSSL 1.1.1+ with TLS 1.3; Lab B requires permissions on a **sandbox** cluster and `kubectl`. `.invalid` domains and test CAs must never be used to validate production.

## 2. Threat Model and Trust Boundaries

Diagram of an API call flow:

```mermaid
flowchart LR
  U["Client / ingress"] -->|"HTTPS"| G["Gateway"]
  G -->|"TLS or mTLS, config-dependent"| C["checkout Pod"]
  C -->|"mTLS east-west"| O["orders Pod"]
  O -->|"mTLS east-west"| P["payments Pod"]
  P -->|"TLS"| D["Database / external API"]
  CA["Workload identity / CA"] -. "Issues & rotates SVID/certificates" .-> C
  CA -. "Issues & rotates SVID/certificates" .-> O
  CA -. "Issues & rotates SVID/certificates" .-> P
```

From the diagram alone, you cannot conclude every hop is encrypted. Inspect **each segment**:

- Client → gateway: typically public HTTPS. If TLS terminates at the gateway, gateway → Pod may be plaintext unless re-encryption/mTLS is configured.
- Pod → Pod in-cluster: may use direct TLS, mesh mTLS, CNI-level encryption only, or no encryption at all.
- Pod → out-of-cluster service: requires TLS, hostname/SAN verification, and egress controls; never assume an HTTP request uses HTTPS merely because it routes through a gateway.
- App → proxy/sidecar **within the same Pod**: in some mesh models, this internal hop may remain plaintext; mTLS applies between proxy/workload endpoints and does not replace in-Pod process/volume protection.
- Node → node: WireGuard/IPsec can encrypt overlay traffic without proving which ServiceAccount originated each call.

### 2.1. Adversaries and Misconfigurations to Consider

| Risk | Example | Relevant Control |
| --- | --- | --- |
| Traffic eavesdropping | Attacker can observe network links between nodes | TLS/mTLS, tunnel encryption where suitable |
| Server impersonation | DNS/routing steers client to rogue server, client skips hostname verification | Verify chain + SAN/hostname, trust root |
| Client impersonation | Rogue Pod calls internal API requiring no client cert | mTLS and binding caller identity |
| Valid client, wrong permissions | `analytics` holds a trusted-CA cert yet calls order deletion API | AuthorizationPolicy + app authz |
| Overly permissive CA issuance | Every team can issue certs for any service name | Issuance RBAC, separate trust domains |
| Private key exposure | Key baked into image, logs, ConfigMap, or CI artifacts | Secret management, short TTL, rotate/revoke, audit |
| Weak TLS versions | TLS 1.0/1.1 or weak ciphers enabled | Prefer TLS 1.3, safe TLS 1.2 where needed, policy config |
| Plaintext bypass path | Service exposes an extra HTTP port missed by policy | Port inventory, default-deny, negative testing |
| Permissive mesh config | Unmeshed client still calls workloads | `STRICT` mTLS by scope, audit exclusions |
| Over-trusting the node | Compromised node reads Pod memory or sidecar cert/key | Node hardening and isolation; mTLS does not solve host compromise |

**Notably:** Even perfect TLS cannot protect data once a legitimate endpoint is compromised. Image security, secrets, ServiceAccounts, capabilities/seccomp, and runtime detection remain essential alongside it.

## 3. How Do One-Way TLS and mTLS Differ?

### 3.1. Standard TLS: Client Verifies Server

With HTTPS:

1. Client connects to the service name and exchanges handshake parameters (TLS version, ciphers, key shares, SNI, ALPN if applicable).
2. Server presents its certificate chain; client verifies signature, trust root, validity window, certificate purpose, and **identity in SAN**.
3. Both sides establish session keys protecting confidentiality and integrity of post-handshake messages.
4. Client sends HTTP/gRPC over the protected channel.

The client **does not need a certificate** in one-way TLS. The server can authenticate callers via JWT tokens, API keys, cookies, or other application-layer mechanisms. Thus **one-way TLS is still secure TLS** when server verification is strict and client auth/app authorization are appropriate.

### 3.2. mTLS: Both Sides Verify Identity

In mTLS, the server requires the client to present a certificate and verifies proof of possession of the matching private key during the handshake. Conceptual flow:

```mermaid
sequenceDiagram
  participant C as checkout (client)
  participant S as orders (server)
  C->>S: ClientHello (SNI, protocol, key share)
  S-->>C: Server certificate + handshake proof
  C->>C: Verify CA chain, SAN, expiry, EKU
  S-->>C: CertificateRequest
  C->>S: Client certificate + proof of possession
  S->>S: Verify client CA chain, EKU, identity
  C->>S: Encrypted application request
  S->>S: Authorization: is checkout allowed on this endpoint?
  S-->>C: Encrypted application response
```

Exact message ordering depends on TLS version, e.g., TLS 1.3, so the diagram shows each party's responsibilities. **mTLS does not mean the server automatically knows the client is authorized:** identity extracted from the certificate (URI/DNS SAN, SPIFFE ID, or org-approved field) must be mapped to policy.

### 3.3. Quick Comparison

| Property | One-Way TLS | mTLS |
| --- | --- | --- |
| Traffic encryption/integrity | Yes, if handshake and config are valid | Yes |
| Client verifies server | Mandatory per security policy | Mandatory per security policy |
| Server verifies client via TLS cert | Optional / not required | Yes |
| Server knows caller identity | Via another auth layer or unknown | Via verified client certificate identity |
| Per-API authorization | Still must be designed separately | Still must be designed separately |
| Certificate lifecycle | Usually server cert + trust root | Both server and client cert/key + trust root |
| Multi-Pod operations | App integrates or proxy terminates | Requires tighter PKI/rotation/identity controls |

## 4. PKI Structure: CA, Leaf Certificates, and Trust Bundles

An internal deployment might use an offline root CA, one or more intermediate CAs with scoped issuance rights, and leaf certificates issued to workloads.

```text
Root CA (securely distributed trust anchor)
    └── Intermediate CA (issuer for trust domain)
          ├── orders server certificate (serverAuth)
          ├── checkout client certificate (clientAuth)
          └── payments workload certificate (per policy)
```

**Root CA private keys must not live inside images/Pods.** A Pod only needs the appropriate public trust bundle to verify peers, plus **its own** leaf private key/certificate if performing mTLS. Certificate signing rights belong to dedicated CA issuers, never all applications.

### 4.1. What to Check on a Certificate

| Attribute | Example | How to Evaluate |
| --- | --- | --- |
| Issuer/chain | Organization-trusted intermediate issuer | Verify chain to exact trust anchor; never trust arbitrary CAs |
| `notBefore` / `notAfter` | 01:00 to 13:00 UTC | Within validity window with accurate system clocks |
| Subject Alternative Name (SAN) | `DNS:orders.mtls-lab.svc` | Client matches against **intended target name**; never rely solely on CN |
| Extended Key Usage (EKU) | `serverAuth` or `clientAuth` | Certificate matches role when authenticating server/client |
| Key Usage | `digitalSignature`, etc. | Matches key type/TLS policy and certificate purpose |
| Basic Constraints | `CA:FALSE` on leaf | Leaf cannot act as a CA in the chain |
| Public key / signature algorithm | ECDSA or strong RSA per policy | Reject prohibited algorithms or key lengths |
| Private key | Absent from public cert | Protected separately, restricted file/Secret permissions, rotated |

**SNI (Server Name Indication)** lets the client state the target hostname during handshake, helpful when a server hosts multiple certificates. **SNI does not replace SAN verification** and is not proof of client authentication. Likewise, a valid CA chain with the wrong hostname must be rejected.

### 4.2. Certificate Identity and Workload Identity

Two common identity styles:

- **DNS identity**: `orders.mtls-lab.svc` or a public hostname. Clients verify the hostname; suits many HTTPS applications.
- **Workload identity**: a logical identity like `spiffe://example.org/ns/payments/sa/checkout` placed in a URI SAN per SPIFFE X.509 SVID or equivalent token. Suits authorization by service account/workload without relying on IPs or DNS.

**A SPIFFE ID does not materialize just by writing `spiffe://...` into a certificate.** A managed trust domain and attestation/issuer system (such as SPIRE or a mesh control plane) must guarantee only the rightful workload receives that identity. Self-signed lab certificates prove TLS mechanics, **not a production-attested SVID**.

### 4.3. CA Trust Must Be Scoped

A server accepting any client certificate signed by the same CA **does not mean** only `checkout` is permitted. If other teams hold valid certificates from that CA, they can also complete mTLS handshakes. Add an **authorization** layer checking exact identity after chain verification; in multi-tenant environments, consider separate trust domains, issuers, and policies to limit blast radius.

## 5. Ways to Implement Service-to-Service Encryption

| Model | Where TLS Terminates | Advantages | Limitations to Manage |
| --- | --- | --- | --- |
| **App-managed TLS/mTLS** | Inside the application process | Connection protected all the way to the app; clear control over TLS and identity | Must handle certs/keys, reloads, client policies, and language/framework quirks |
| **Ingress/Gateway TLS termination** | At ingress/gateway | Sensible for cluster ingress; centralizes certs | Gateway→app leg may be plaintext unless re-encrypted |
| **Sidecar/ambient service mesh** | At data-plane proxy/mesh node per model | Workload identity, automated mTLS, unified policies | Must trust control plane, proxy/keys, mesh coverage; app→proxy may be plaintext |
| **CNI/node overlay encryption** | Network layer between nodes/pods per CNI | Encrypts overlay without modifying apps | Does not authenticate app identity or authorize API calls |
| **TLS via egress gateway** | App→egress/gateway→external per config | Simplifies controlling/auditing outbound cluster calls | Must track every hop, upstream TLS verification, and egress permissions |
| **NetworkPolicy** | Does not terminate TLS; L3/L4 filter | Restricts who can open connections | **No encryption**; does not replace mTLS or L7 authz |

### 5.1. Choosing an Approach

- For services already supporting HTTPS/gRPC TLS well where teams can manage certs: app-level TLS fits nicely, especially when end-to-process authentication is required.
- For diverse polyglot microservices needing consistent identity and authorization: a service mesh reduces per-app cert operations, though proxy overhead, upgrades, and plaintext boundaries must be evaluated.
- For node-to-node encryption: CNI overlay encryption is a useful defense-in-depth layer; **never mistake it for service-to-service mTLS**.
- For public APIs behind a gateway: document both public TLS and **backend** connections. Terminating TLS at ingress with backend HTTP may fit a narrow threat model, yet must never be labeled "end-to-end encryption" while a plaintext hop exists.

## 6. Design Identity and Authorization Before Configuring TLS

Start with a **communication matrix**, not a list of open ports:

| Caller | Callee | Protocol/port | Expected Identity | Permissions Required |
| --- | --- | --- | --- | --- |
| `checkout` | `orders` | gRPC/TLS 8443 | `spiffe://prod.example/ns/shop/sa/checkout` | `CreateOrder`, `GetOrder` |
| `orders` | `inventory` | HTTPS 8443 | `spiffe://prod.example/ns/shop/sa/orders` | `ReserveStock` |
| `orders` | `payments` | HTTPS 8443 | `spiffe://prod.example/ns/shop/sa/orders` | `AuthorizePayment`, no refund |
| `analytics` | `orders` | HTTPS 8443 | `spiffe://prod.example/ns/analytics/sa/reporting` | Read aggregated data only |
| `debug-pod` | `payments` | Disallowed | Any debug identity | **Deny** |

Identities above are **design illustrations**; to run in practice, issuers must mint matching identities and authz must map the exact SAN/claim formats supported by your tooling.

### 6.1. Policy Principles

1. Servers accept certificates only from approved issuers/trust domains.
2. Servers or policy engines **derive identity from the verified certificate**, never from client-supplied HTTP headers (such as `X-Client-ID`).
3. Authorize by **principal/service identity and action**, not just Pod IP or namespace.
4. For L7 APIs, enforce method/path/gRPC method where supported; keep data/resource ownership checks inside the application.
5. Default-deny requests with no identity, unlisted identities, or insufficient roles.
6. Never put production private keys/certs into container images, Git, Dockerfiles, ConfigMaps, or CI logs.

### 6.2. Do Not Confuse Distinct Identities

- A Kubernetes ServiceAccount identifies a Pod to the API server and can attest the workload to an SVID issuer.
- A SPIFFE ID or certificate SAN used in mTLS is the identity verified directly by the peer.
- Registry credentials pull images; they do not authorize calling internal services.
- End-user JWTs authorize user-level operations; they do not replace authenticating the forwarding service.
- SNI/`Host` headers name the target server, **not** proof that the client belongs to a ServiceAccount.

A sensitive request may require **both** mTLS authenticating the calling service and a JWT authenticating the user, with policy checking both contexts before acting.

## 7. Secure TLS Configuration: Essential Choices

### 7.1. TLS Versions and Algorithms

- Prefer TLS 1.3 where all endpoints support it; allow TLS 1.2 only with organization-approved ciphers/protocols.
- Disable SSLv2/SSLv3, TLS 1.0/1.1, and weak ciphers per security baseline.
- Use patched TLS libraries with mandatory certificate/hostname verification enabled.
- For gRPC/HTTP/2, verify proper **ALPN** (e.g., `h2`) and proxy protocol forwarding; TLS can succeed while wrong ALPN breaks the app.
- Be cautious with TLS 1.3 0-RTT for side-effecting operations due to replay risks; do not enable without anti-replay controls and full app understanding.

### 7.2. Never Disable Verification

The configurations below belong **only in controlled failure testing**, never in production:

```text
curl -k / --insecure
verify=False in HTTP clients
InsecureSkipVerify=true in Go
NODE_TLS_REJECT_UNAUTHORIZED=0
Skipping hostname verification to avoid SAN errors
Trusting any certificate from any CA
```

When a certificate mismatches its SAN, the fix is **reissuing the certificate with the right identity or calling the right service name**, never disabling hostname checks.

### 7.3. Protecting Certificates and Private Keys

- CA private keys belong in dedicated key management/issuer systems, never in business Pods/CI jobs.
- Leaf private keys belong in secret stores/CSI/SPIFFE Workload API or strictly RBAC-scoped Kubernetes Secrets; never bake into images.
- Kubernetes Secrets require least-privilege RBAC, encryption at rest, auditing, backup policies, and CSI/operator access controls.
- Keep validity short **aligned with auto-renewal**, without rotating faster than applications can reload.
- Monitor expiration, renewal failures, revocations, and verification continuity during CA migrations.
- Never log private keys, client tokens, or HTTP `Authorization` headers into logs/traces. Public certificates may be inspected for checks, avoiding unnecessary collection.

## 8. Lab A — Creating a Lab CA and Verifying mTLS with OpenSSL

**Goal:** issue a CA and leaf certs in a private temporary directory, require client certificates on the server, and test valid connections, missing client certs, and mismatched hostnames. This lab uses loopback `127.0.0.1` only, sending no credentials onto public networks.

**Prerequisites:** Bash, OpenSSL 1.1.1+ supporting `-addext` and TLS 1.3; port `8443` unused on the lab machine. Two terminals sharing the same lab directory. **Never use CAs created here in production.**

### Step 1 — Create Private Directory and CA

On your workstation, open Terminal A:

```bash
umask 077
mkdir -p "$HOME/mtls-container-lab"
cd "$HOME/mtls-container-lab"

openssl req -x509 -newkey rsa:3072 -nodes \
  -keyout ca.key -out ca.crt \
  -days 2 -sha256 \
  -subj "/CN=Container mTLS Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl x509 -in ca.crt -noout -subject -issuer -dates
```

`ca.key` is the **private key** capable of signing certificates in the lab. `-nodes` creates an unencrypted key for demo convenience; filesystem permissions are restricted via `umask 077`. In production, protect CA keys in trusted key management and never distribute CA private keys to Pods.

### Step 2 — Issue Server Certificate with Exact DNS SAN

Create an extensions file used during signing:

```bash
cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:orders.mtls-lab.svc,DNS:orders.mtls-lab.svc.cluster.local
EOF

openssl req -new -newkey rsa:3072 -nodes \
  -keyout server.key -out server.csr \
  -subj "/CN=orders.mtls-lab.svc"

openssl x509 -req -in server.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out server.crt -days 1 -sha256 -extfile server.ext

openssl x509 -in server.crt -noout \
  -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

Including both DNS names in the SAN lets us reuse the same server certificate locally with `-verify_hostname orders.mtls-lab.svc` and later with Kubernetes Service DNS. Clusters with a custom domain other than `cluster.local` can still use the short name `orders.mtls-lab.svc` if internal DNS supports it.

### Step 3 — Issue Client Certificate

```bash
cat > client.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
subjectAltName=URI:urn:mtls-lab:client-a
EOF

openssl req -new -newkey rsa:3072 -nodes \
  -keyout client.key -out client.csr \
  -subj "/CN=mtls-lab-client-a"

openssl x509 -req -in client.csr \
  -CA ca.crt -CAkey ca.key -CAserial ca.srl \
  -out client.crt -days 1 -sha256 -extfile client.ext

openssl verify -CAfile ca.crt -purpose sslserver \
  -verify_hostname orders.mtls-lab.svc server.crt

openssl verify -CAfile ca.crt -purpose sslclient client.crt
```

**Expected:** both `openssl verify` commands return `OK`. This checks the chain and requested constraints, **not** correspondence with a production identity system. Distribute only `ca.crt` (public), `server.crt`/`server.key` to the server, and `client.crt`/`client.key` to the client; **never** copy `ca.key` into containers.

### Step 4 — Start HTTPS Test Server Requiring Client Certs

In Terminal A, from the lab directory:

```bash
openssl s_server \
  -accept 127.0.0.1:8443 \
  -cert server.crt -key server.key \
  -CAfile ca.crt \
  -Verify 1 -verify_return_error \
  -tls1_3 -www
```

This is OpenSSL's HTTP/TLS test server, **not a production application**. `-Verify 1` (capital V) requires the client to present a certificate and sets the verify depth to this example value. `-verify_return_error` turns verification failures into hard errors rather than logging and continuing. Terminal A keeps running to accept connections.

### Step 5 — Connect Validly with Client Certificate

Open Terminal B and change into the same lab directory:

```bash
cd "$HOME/mtls-container-lab"

printf 'GET / HTTP/1.0\r\nHost: orders.mtls-lab.svc\r\n\r\n' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername orders.mtls-lab.svc \
    -verify_hostname orders.mtls-lab.svc \
    -verify_return_error \
    -CAfile ca.crt \
    -cert client.crt -key client.key \
    -tls1_3 -quiet
```

**Expected:** handshake succeeds and OpenSSL's HTTP test page returns; output details vary by version. The client verified the server by CA and hostname; the server verified the client cert by CA/purpose in mandatory client-cert mode.

**Must be stated clearly:** this test server **only requires a cert issued by the trusted lab CA**, without checking whether `urn:mtls-lab:client-a` is authorized to call a specific business API. Authorization must be added in real systems.

### Step 6 — Negative Test: Missing Client Certificate

Still in Terminal B:

```bash
printf 'GET / HTTP/1.0\r\nHost: orders.mtls-lab.svc\r\n\r\n' |
  openssl s_client \
    -connect 127.0.0.1:8443 \
    -servername orders.mtls-lab.svc \
    -verify_hostname orders.mtls-lab.svc \
    -verify_return_error \
    -CAfile ca.crt \
    -tls1_3 -quiet
```

**Expected:** authenticated request fails to complete; a TLS alert regarding certificate required or equivalent error appears. **Do not** judge by an isolated `Verification: OK` line: that line may refer only to *the client successfully verifying the server certificate*, while the server still rejects the missing client cert.

### Step 7 — Negative Test: Wrong Hostname

Still sending a valid client cert, yet requiring server verification against a name **absent from SAN**:

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.mtls-lab.svc \
  -verify_hostname not-orders.mtls-lab.svc \
  -verify_return_error \
  -CAfile ca.crt \
  -cert client.crt -key client.key \
  -tls1_3 -brief < /dev/null
```

**Expected:** hostname mismatch and non-zero exit code; the client must not proceed to exchange application data. The name passed via `-verify_hostname` must match the server cert's SAN, not merely CN or SNI.

### Step 8 — Gather Evidence and Clean Up

| Check | PASS Indicator | Accurate Interpretation |
| --- | --- | --- |
| Valid server cert | `openssl verify ... -verify_hostname` returns OK | Chain and hostname valid under lab CA |
| Valid client cert | `openssl verify ... -purpose sslclient` returns OK | Cert valid for `clientAuth` |
| With client cert | HTTPS test page returned | TLS with client cert completed |
| Without client cert | No successful HTTP response | Server requires client cert |
| Wrong hostname | Client reports verification error | SAN check not bypassed |
| `client-a` authorized | **Not yet tested** | Requires separate authz by SAN/principal |

Stop `s_server` with Ctrl+C. Only after finishing Kubernetes Lab B and no longer needing the certs:

```bash
cd "$HOME"
# Verify the exact lab directory before deleting:
# rm -rf -- "$HOME/mtls-container-lab"
```

Never place `ca.key` in Git, CI artifacts, screenshots, or any container image. Never cite lab outputs to declare production PKI secure.

## 9. Lab B — Encrypting and Requiring Client Certs Between Two Kubernetes Pods

**Goal:** turn the certificates from Lab A into an internal HTTPS API on Kubernetes. An Nginx server runs at Service `orders.mtls-lab.svc:8443` and requires mTLS. A client Pod holds its own private key/cert; we test requests with and without the client certificate.

**Prerequisites:** Linux test cluster, working internal DNS, permissions to create namespaces/Pods/Deployments/Services/Secrets, and ability to pull `nginxinc/nginx-unprivileged:stable-alpine` and `curlimages/curl:8.12.1`. Tags are demo examples; production should pin verified image digests. This lab **does not use** production permissions or certificates. The YAML files below are created by the learner in the lab environment, unrelated to Knowledge lesson files.

### Step 1 — Create Namespace and Two Kubernetes Secrets

On a machine with `kubectl`, from the directory containing Lab A's `server.crt`, `server.key`, `client.crt`, `client.key`, `ca.crt`:

```bash
cd "$HOME/mtls-container-lab"
kubectl create namespace mtls-lab

kubectl -n mtls-lab create secret generic orders-server-pki \
  --from-file=server.crt=server.crt \
  --from-file=server.key=server.key \
  --from-file=ca.crt=ca.crt

kubectl -n mtls-lab create secret generic orders-client-pki \
  --from-file=client.crt=client.crt \
  --from-file=client.key=client.key \
  --from-file=ca.crt=ca.crt

kubectl -n mtls-lab get secrets \
  orders-server-pki orders-client-pki -o name
```

Store only each workload's **leaf key** in its respective Secret; CA private key `ca.key` always stays outside the cluster. In production, avoid manual certificate provisioning: use an issuer/secret manager/SPIFFE Workload API with proper RBAC and encryption at rest.

### Step 2 — Create Nginx ConfigMap, Deployment, Service, and Client Pod

Save the following manifest as `mtls-k8s.yaml` on the lab machine:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-nginx
  namespace: mtls-lab
data:
  default.conf: |
    server {
      listen 8443 ssl;
      server_name orders.mtls-lab.svc;

      ssl_certificate /mtls/server.crt;
      ssl_certificate_key /mtls/server.key;
      ssl_client_certificate /mtls/ca.crt;
      ssl_verify_client on;
      ssl_verify_depth 2;
      ssl_protocols TLSv1.2 TLSv1.3;

      location / {
        default_type text/plain;
        return 200 "mTLS connection established\n";
      }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mtls
  namespace: mtls-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-mtls
  template:
    metadata:
      labels:
        app: orders-mtls
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        fsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: nginxinc/nginx-unprivileged:stable-alpine
          ports:
            - name: https
              containerPort: 8443
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tls
              mountPath: /mtls
              readOnly: true
            - name: nginx-conf
              mountPath: /etc/nginx/conf.d/default.conf
              subPath: default.conf
              readOnly: true
          readinessProbe:
            tcpSocket:
              port: https
            initialDelaySeconds: 2
            periodSeconds: 5
      volumes:
        - name: tls
          secret:
            secretName: orders-server-pki
            defaultMode: 0440
        - name: nginx-conf
          configMap:
            name: orders-nginx
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: mtls-lab
spec:
  selector:
    app: orders-mtls
  ports:
    - name: https
      port: 8443
      targetPort: https
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: mtls-client
  namespace: mtls-lab
  labels:
    app: mtls-client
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
    - name: client
      image: curlimages/curl:8.12.1
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: tls
          mountPath: /mtls
          readOnly: true
  volumes:
    - name: tls
      secret:
        secretName: orders-client-pki
        defaultMode: 0440
```

**Configuration notes:**

- Nginx listens on port 8443, requiring no low-port binding capability.
- `ssl_verify_client on` requires a client certificate issued by the trusted lab CA; `ssl_client_certificate` uses the **public CA certificate**.
- Server cert carries DNS SAN `orders.mtls-lab.svc`, matching the Service hostname the client calls.
- Each Pod mounts only **its own** Secret; never put the client private key in the server or vice versa.
- `fsGroup` and `defaultMode: 0440` allow the non-root process to read the leaf key in the Secret volume via group permissions. Verify empirically since CSI/security contexts can handle permissions differently.
- TCP readiness probes only verify the socket is open—they **do not prove TLS chain/client auth succeeded**. Deeper health checks can be used, but never put production certs into uncontrolled probes.
- ConfigMap `subPath` mounts do not receive automatic content updates like standard projected volumes; roll out the server after config edits. Changing the cert volume also does not make Nginx reload already-opened certificates automatically.

### Step 3 — Deploy and Wait for Readiness

```bash
kubectl apply -f mtls-k8s.yaml

kubectl -n mtls-lab rollout status \
  deployment/orders-mtls --timeout=120s

kubectl -n mtls-lab wait --for=condition=Ready \
  pod/mtls-client --timeout=120s

kubectl -n mtls-lab get pods,services
```

If the server Pod fails to run, inspect Pod conditions and app logs **without exposing private keys**:

```bash
kubectl -n mtls-lab describe pod \
  -l app=orders-mtls

kubectl -n mtls-lab logs deployment/orders-mtls \
  --container=server --tail=80
```

On failure, distinguish image pull, certificate path/permissions, Nginx syntax, CNI/DNS, and policy issues. Never enable `privileged` or disable TLS verification to make the lab "pass".

### Step 4 — Successful mTLS Connection

```bash
kubectl -n mtls-lab exec mtls-client -- \
  curl --noproxy '*' --fail --show-error --silent \
    --cacert /mtls/ca.crt \
    --cert /mtls/client.crt \
    --key /mtls/client.key \
    https://orders.mtls-lab.svc:8443/
```

**Expected:** response body `mTLS connection established`; `curl` exits 0. In this connection, the client verifies the server's chain and hostname, and the server requests/verifies the client cert.

### Step 5 — Negative Test: Omit Client Certificate

```bash
kubectl -n mtls-lab exec mtls-client -- \
  curl --noproxy '*' --fail --show-error --silent \
    --cacert /mtls/ca.crt \
    https://orders.mtls-lab.svc:8443/
```

**Expected:** request fails. With Nginx, typically HTTP 400 or an equivalent TLS/HTTP error; `curl --fail` exits non-zero. The client trusting the server CA alone is insufficient to call this API.

**Do not test with `curl -k`:** that disables server identity verification. If the hostname mismatches, fix the SAN or connection name rather than skipping verification.

### Step 6 — Verify Running Configuration

```bash
kubectl -n mtls-lab get deployment orders-mtls \
  -o jsonpath='{.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}'

kubectl -n mtls-lab get service orders -o wide
kubectl -n mtls-lab get pod mtls-client -o wide
```

**Questions to answer:** Is the client using the URL matching the DNS SAN? Did the server require a client certificate? Can the client Pod read the server's key? Was the CA private key ever placed in the cluster? Are any plaintext HTTP paths left open?

### Step 7 — Restrict Access with NetworkPolicy (CNI-Dependent)

If your cluster CNI **supports and enforces Kubernetes NetworkPolicy**, you can allow only Pods labeled `app: mtls-client` in the lab namespace to reach the server Pod on TCP 8443:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-only-client
  namespace: mtls-lab
spec:
  podSelector:
    matchLabels:
      app: orders-mtls
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: mtls-client
      ports:
        - protocol: TCP
          port: 8443
```

This **does not encrypt data** and **does not prove the client holds a valid certificate**; it only constrains flows at the label/network layer. If the CNI does not enforce NetworkPolicy, adding the object provides no isolation. In production, also include egress/DNS policies and rules for health/monitoring if needed.

### Step 8 — Clean Up Lab

```bash
kubectl -n mtls-lab delete pod mtls-client --ignore-not-found
kubectl -n mtls-lab delete deployment orders-mtls --ignore-not-found
kubectl -n mtls-lab delete service orders --ignore-not-found
kubectl -n mtls-lab delete configmap orders-nginx --ignore-not-found
kubectl -n mtls-lab delete secret \
  orders-client-pki orders-server-pki --ignore-not-found
kubectl -n mtls-lab delete networkpolicy \
  orders-only-client --ignore-not-found

# Delete the namespace only if created by this lab and
# verified to contain no other resources:
# kubectl delete namespace mtls-lab
```

Lab B **proves mutual certificate authentication and TLS on a specific connection**, yet **does not prove** an identity like `checkout` is authorized for `CreateOrder`. To achieve authorization, enforce policies based on verified SAN/SPIFFE principals or check roles in the application.

## 10. Why Successful mTLS Is Not Sufficient Authorization

In the Nginx lab, `ssl_verify_client on` accepts any client holding a valid-purpose certificate issued by the **lab CA**. If that same CA issues a certificate to `client-b`, `client-b` can complete the handshake, even though only `client-a` should call the API.

A sound control model:

```text
Valid certificate chain?
   ├─ No  → DENY handshake
   └─ Yes
       |
       v
Client identity extracted from verified cert?
   ├─ Unknown/invalid → DENY
   └─ Yes
       |
       v
Identity allowed by policy for method/path/resource?
   ├─ No  → DENY application request
   └─ Yes → ALLOW (after remaining business checks)
```

**Never trust client-supplied header values** as authentication proof. If a reverse proxy injects an identity header for the backend, strip/overwrite any incoming client headers, define the backend trust boundary, and secure backend connectivity so nobody can call the backend directly with forged headers.

### 10.1. Verify Identity via SAN, Not Self-Declared CN

In SPIFFE-based systems, SVID certificates carry a URI SAN containing the SPIFFE ID; policy verifies that the identity was issued by a trusted issuer to the right workload. For DNS-based HTTPS, clients verify server identity via DNS SANs. A certificate whose CN matches the service name while having the wrong SAN does not count as valid for that hostname.

### 10.2. Encryption Does Not Replace Data-Layer Authorization

Even when `checkout` is permitted to call `GetOrder`, the application must still verify whether it may read that specific order ID based on user/customer context and business rules. mTLS only supplies strong caller identity when PKI is configured properly.

## 11. Service Mesh: Automating mTLS and Identity Policies

A service mesh can automate certificate issuance/rotation and mTLS between enrolled workloads while enforcing L4/L7 policies. Sidecar and ambient models have different encryption boundaries. Never equate "namespace has an injection label" with "all network paths are encrypted".

### 11.1. Istio Example: Requiring `STRICT` mTLS

The snippet below illustrates an **Istio** resource (requiring CRDs/control plane, active data plane, and meshed workloads). It is not a standalone manifest for Kubernetes without Istio:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: payments
spec:
  mtls:
    mode: STRICT
```

`STRICT` requires inbound traffic to use mesh mTLS for workloads in policy scope. To prove it in practice, inspect peer traffic, check which workloads actually have proxy/ambient data planes, port exclusions, and the active mesh version. Workloads **outside the mesh** may behave differently than assumed.

### 11.2. Istio Example: Only Principal `checkout` May Call `orders`

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-from-checkout
  namespace: payments
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/payments/sa/checkout
      to:
        - operation:
            ports: ["8443"]
```

This example ties access to a mesh-verified service account principal instead of Pod IP alone. The default trust domain is commonly written `cluster.local`, though it can differ per mesh; match your actual identity issuer. This config **restricts only the port**, not HTTP paths or gRPC methods. For granular authz, use L7 policies supported in your deployment mode alongside in-app data permission checks.

**The two policy types have distinct functions:** `PeerAuthentication` mandates mTLS; `AuthorizationPolicy` decides which principal may call what. Neither **replaces** the other.

### 11.3. What to Verify in a Mesh

- Workloads are truly in the data plane: sidecar injected, ztunnel/waypoint, or equivalent mode.
- Source and destination identities match the right trust domain without falling back to plaintext/permissive.
- Policies block missing certificates, unmeshed peers, and unauthorized principals.
- Certificates are issued/renewed by a trusted control plane without leaking private keys in logs/volumes.
- After mesh mode switches/upgrades, HTTP/gRPC policies work as intended; some L7 features require waypoints/sidecars.
- Health checks, probes, ingress/egress, and external services are not accidentally left out of inventory.

**Never use a single "mesh mTLS enabled" flag as sole proof.** Compare the config pushed to proxies against real connection behavior.

## 12. CNI Encryption, NetworkPolicy, and mTLS: Three Distinct Layers

### 12.1. CNI/Node Encryption

Solutions can encrypt overlay or node-to-node transport using IPsec/WireGuard depending on CNI and config. This layer is helpful when preventing node-to-node traffic eavesdropping on underlying network infrastructure. However:

- It does not necessarily protect the app-process → node-proxy hop or data after decryption on the node.
- It does not provide ServiceAccount/SPIFFE caller identity to the API itself.
- It does not decide whether `orders` may call `payments.refund`.
- You must inspect peer nodes, plaintext fallbacks, key rotation, telemetry, and traffic types bypassing the encrypted datapath.

### 12.2. NetworkPolicy

Kubernetes NetworkPolicy primarily restricts **network connectivity** based on Pod/namespace selectors, IP blocks, and ports/protocols per CNI capabilities. It defines neither TLS handshakes, cert chains, nor app-layer authorization. A Pod allowed to connect on TCP 8443 must still prove client identity if the server mandates mTLS.

### 12.3. Sound Defense Combination

```text
Registry image verification + SBOM/scan
             ↓
Pod hardening / workload identity
             ↓
NetworkPolicy / egress control
             ↓
TLS/mTLS verified peer identity
             ↓
L7 Authorization / business permissions
             ↓
Runtime monitoring + incident response
```

No single layer protects against all risks. Measure defenses at **specific boundaries**—for instance, "Pod `analytics` cannot open TCP to `payments`" differs from "analytics cannot impersonate `orders` to invoke the refund API".

## 13. Managing Certificates in Kubernetes at Scale

Labs A/B intentionally handled certificates manually to show every step, whereas real systems require automation:

- **cert-manager + managed issuers**: issues/renews workload or ingress certificates per policy; design issuers, CSR permissions, secret access, and reloads carefully.
- **SPIFFE/SPIRE**: authenticates workloads via attestation and issues X.509-SVID/JWT-SVIDs for SPIFFE identities; workloads/agents fetch and refresh identities via the Workload API.
- **Service mesh CA/control plane**: issues and rotates proxy certificates tied to platform trust domains and identities without requiring apps to manage keys.
- **External PKI/Vault**: issues role-scoped TTL certificates; needs a broker/agent to handle renewal, mounting, and application reload.

Whichever option is chosen, **the critical security question is "who is allowed to request a certificate for which name/identity?"**. A developer with rights only to create Pods in a test namespace must not be able to obtain a certificate for `payments-prod` simply by specifying that CSR subject.

### 13.1. Certificate Issuance and Rotation Flow

```text
Workload attestation / SA identity
       ↓
Issuer evaluates issuance policy
       ↓
Certificate + private key delivered securely
       ↓
App/proxy authenticates peers and calls services
       ↓
Track TTL, renew before expiration
       ↓
Reload cert/key + update trust bundle with overlap
       ↓
Revoke/retire old certificates and CA safely
```

**Never equate "Secret updated" with "process is using the new certificate".** Applications often cache TLS contexts and private keys in memory. With Nginx, a reload/rollout is usually required to pick up new certs. Some agents/meshes handle hot reloads automatically; verify actual behavior rather than assuming.

### 13.2. Zero-Downtime CA Rotation

Standard sequence when rotating a root/intermediate CA:

1. Add the new trust anchor to recipients' trust bundles (retaining the old CA during transition).
2. Begin issuing new leaf certs from the new issuer; verify mixed handshakes succeed.
3. Confirm all workloads have received and loaded new certificates and all clients/servers trust the new CA.
4. Remove trust for the old CA after the approved overlap window, checking legacy clients and rollback readiness.
5. Record audit logs and handle old private keys/certificates per policy.

Removing the old CA too early breaks unrenewed clients/servers. Keeping the old CA indefinitely allows continued issuance under its scope. Set deadlines, inventories, and rollback plans.

### 13.3. Revocation and Short TTLs

Certificate revocation can rely on CRL/OCSP or mesh/PKI mechanisms, though many internal TLS clients **do not fully enforce revocation checks**. In workload identity systems, short TTLs and rapid rotation bound how long an exposed key remains usable; yet they do not replace isolating the workload, blocking the principal, fixing policies, and investigating active sessions/connections.

## 14. TLS Termination, Re-Encryption, and "End-to-End"

A frequent architectural error is describing:

```text
Browser --HTTPS--> Ingress --HTTP--> orders
```

as "end-to-end encryption". In reality, TLS protects only browser→ingress, while ingress→orders is plaintext. If backend encryption is required, implement:

```text
Browser --HTTPS--> Ingress --TLS/mTLS--> orders
```

with matching hostname validation, trust roots, and client auth on the backend leg. If ingress presents an identity to the backend, the backend must verify ingress identity and enforce policies accepting only authorized callers—never relying on headers set by external requests.

### 14.1. Common Forwarding Traps

| Trap | Consequence | Check |
| --- | --- | --- |
| Gateway skips upstream TLS verification | Encrypted yet fails to verify server identity | Backend CA trust + SAN |
| mTLS between sidecars while app bypasses proxy | Plaintext bypass or skipped authz | Mesh coverage, egress/routing enforcement |
| Plain HTTP health endpoint exposed to network | Leaks metadata or opens unprotected path | Bind scope/NetworkPolicy, check probes |
| "Passthrough" TLS yet gateway expects to inject HTTP identity headers | Headers cannot be injected/vetted as designed | Distinguish TLS passthrough from termination |
| Right SNI with hostname verification disabled | MITM can present wrong-name cert | Enable SAN checks in client TLS library |
| Wildcard/public CA used for client mTLS | Third parties with certs from that CA can authenticate | Private CA/client naming, principal allowlist |
| Reusing backend cert for another Service name | Hostname mismatch | SAN matching real name or proper discovery identity |

## 15. Security Testing: What to Observe

### 15.1. Minimum Test Suite

| Test | Expected | Misconfiguration Commonly Caught |
| --- | --- | --- |
| Client with right CA and right server SAN | TLS handshake succeeds | Accurate chain/SAN/port |
| Client trusting another CA | Rejected | Client skips CA verify or overly broad trust bundle |
| Client connecting with hostname absent from SAN | Rejected | Hostname verification disabled |
| Server requires mTLS, client has no cert | Rejected | `ssl_verify_client optional/off` or permissive mesh |
| Client cert with wrong issuer/expiry/EKU | Rejected | Loose server cert validation |
| Valid client cert but unauthorized principal | Rejected at authz | Verifies CA without authorization |
| Plaintext HTTP path to sensitive API | Absent or blocked | Extra port/route left without TLS |
| Expiring certificate renewed | Zero connection disruption | Key/cert Secret updated without proxy reload |
| Overlapping CA rotation | Old and new work during window | Old CA pulled too early or left forever |
| Service mesh `STRICT` mode | Un-mTLSed peer cannot call | Mesh coverage gaps and bad fallbacks |

### 15.2. Inspecting Public Certificates with OpenSSL

From a test environment able to reach Service DNS and port, with the proper CA:

```bash
openssl s_client \
  -connect orders.mtls-lab.svc:8443 \
  -servername orders.mtls-lab.svc \
  -verify_hostname orders.mtls-lab.svc \
  -verify_return_error \
  -CAfile ca.crt \
  -cert client.crt -key client.key \
  -showcerts < /dev/null
```

Observe issuer, SAN, TLS version, verification result, and certificate chain. Run only from machines with DNS/routes to the Service. The command prints **public cert chains** and sensitive infrastructure metadata without needing private keys. Never paste `Authorization` headers or secrets into logs/tickets. `-showcerts` shows presented certs, **not identity/authorization enforcement**.

### 15.3. Limitations of Packet Capture

Packet capture/eBPF on a node can show TLS handshakes/records instead of plaintext HTTP on the observed segment. However:

- Seeing ciphertext does not prove the client verified hostname or the server verified client cert.
- TLS 1.3 encrypts many handshake messages; absence of visible certs in pcaps does not prove absence of client auth.
- Network captures can contain sensitive data and require elevated node access; use only approved tools in appropriate environments.
- To establish mTLS and authz, rely on **TLS configs + negative test results + identity/audit logs**.

## 16. mTLS Troubleshooting Workflow

| Symptom | Possible Cause | Safe Check |
| --- | --- | --- |
| `certificate verify failed` | Untrusted CA, missing intermediate chain, expired, clock skew | Check chain/expiry/trust root; never use `-k` |
| `hostname mismatch` | Wrong server SAN, called via different DNS name | Compare URL/SNI/SAN, issue right cert |
| `certificate required` / missing client cert | Server requires mTLS, client sent no cert | Check client cert/key and TLS library config |
| `bad certificate` / `unknown ca` | Invalid client cert issuer/EKU, mismatched trust bundle | Verify client chain, issuer policy, validity |
| TLS established yet HTTP 403 | Valid client identity lacks permission | Check authorization policy and actual principal |
| gRPC `UNAVAILABLE` after enabling TLS | ALPN h2/HTTP2, name resolution, route, cert | Check protocol/ALPN and upstream proxy |
| Fails on only one node | Divergent trust bundle/clock/runtime config | Compare node versions, certs, dataplane routing |
| Disruption right after renewal | Server didn't reload cert, old CA removed | Check rollout, keypair, trust overlap |
| Sidecar reports mTLS yet plaintext HTTP exists | Traffic bypass, excluded port, or local app→sidecar | Trace real path and mesh mode |
| External egress API fails auth | TLS server auth vs. token/API auth | Separate certificate errors from API/token errors |

**Never "fix" issues by enabling plaintext, disabling TLS verification, sharing client private keys across services, or switching an entire namespace to permissive mode.** Pinpoint the exact failing layer: DNS/routing, TCP, TLS handshake, identity, authorization, or business logic.

## 17. CI/CD and DevSecOps: Connecting mTLS to the Image Lifecycle

Runtime network protection works only if artifacts and identities are governed from build time:

1. **Image build:** keep private keys, tokens, and CA signing keys out of Docker layers, `ARG`, `ENV`, and build caches; use build secret mounts if strictly needed.
2. **Scan/SBOM/sign:** ensure images are patched, track dependency/TLS library versions; sign and verify images/provenance prior to deploy.
3. **Registry:** separate pull/push rights, protect release artifacts by digest; service-to-service mTLS does not replace registry authentication.
4. **Deploy:** apps/meshes obtain short-lived certs from trusted issuers, never static private keys from repos.
5. **Kubernetes admission:** enforce image, `securityContext`, ServiceAccount, namespace, ingress/egress, and mesh enrollment policies.
6. **Runtime:** check `STRICT` mTLS/identity, authorization policies, outbound external API calls, and unprotected ports.
7. **Incident response:** when a key/CA or workload is compromised, revoke identity, rotate keys, and assess active connections.

An effective pipeline must test **negative behaviors**: missing certs, wrong signer/identity, wrong SAN, unauthorized callers. Testing only one valid client succeeds is insufficient.

## 18. Analysis Scenarios

### Scenario A — HTTPS Enabled Without Hostname Verification

A client uses HTTPS yet sets `InsecureSkipVerify=true` to connect through a Service DNS name differing from the certificate.

**Assessment:** traffic may still be encrypted to some endpoint, yet the client fails to verify server identity per policy, opening MITM risk. Fix the SAN/DNS/trust rather than disabling verification.

### Scenario B — Mesh mTLS Active Yet Every Team Calls Payments

A mesh issues certs to every workload and enforces `STRICT` mTLS, yet lacks granular authorization policies.

**Assessment:** every workload holding a cert from the trusted CA can connect/call `payments` unless restricted by another policy. Bind allowed principals and API methods, plus in-app business permission checks.

### Scenario C — Node-to-Node WireGuard Encryption Only

CNI encryption is enabled. Operations claims mutual authentication now exists between all microservices.

**Assessment:** node tunnels do not equal application-identity mTLS. Client/server TLS or mesh identities and authorization must still be implemented separately.

### Scenario D — Certificate Renewed Yet Service Reports Expired

A new Kubernetes Secret appears, while Nginx keeps serving the old in-memory certificate.

**Assessment:** verify TLS reload and rollout mechanisms; implement overlapping rotation, liveness checks, and canaries; never assume Secret updates reload running processes.

### Scenario E — Lab CA Private Key Exposed

A CI job accidentally uploads a CA signing key to an artifact server.

**Assessment:** severe incident: anyone holding the CA key can forge certs within that trust domain. Restrict/revoke trust in that CA, stand up a new CA, reissue leaf certs, audit systems trusting the old CA, and plan recovery; deleting the CI artifact alone does not eliminate key exposure risk.

### Scenario F — Sidecar mTLS Present While App Keeps a Debug Port

A Pod protects its API port with a sidecar proxy, yet the container leaves an HTTP debug port open bypassing the proxy/policy.

**Assessment:** inventory all ports, network paths, and bypasses; block debug ports via localhost binding/NetworkPolicy, check proxy interception, and remove unneeded endpoints. Testing must cover unapproved paths too.

### Scenario G — Client Cert Signed by CA Yet Wrong Role

A client holds a cert from the organization's CA, yet belongs to `reporting`, which must not call `payments.refund`.

**Assessment:** the handshake may succeed, yet the request must be denied at authorization. If the server only sets `ssl_verify_client on`, least-privilege is not met.

## 19. Incident Response for Key Exposure or Service Impersonation

Recommended mTLS response workflow:

1. **Scope facts:** identify which private key/cert/CA leaked, subject/SAN, issuer, serial, validity window, and affected workloads/endpoints.
2. **Isolate workload and restrict access:** block suspect principals via AuthorizationPolicy/network policy, isolate Pods/runners, and preserve evidence properly.
3. **Revoke or disable trust:** per PKI/mesh capabilities, revoke or untrust the compromised cert/issuer; on CA compromise, evaluate all certs issued by that CA.
4. **Generate new keys and rotate:** reissue leaf certs, refresh trust bundles, roll out/reload; coordinate overlap to avoid uncontrolled outages.
5. **Audit access:** correlate authz logs, service-to-service calls, cert serials/SPIFFE principals, API actions, and secret-issuer audit trails.
6. **Check existing sessions:** rotating certificates does not necessarily drop already-established TLS connections/sessions; consider draining/restarting appropriately.
7. **Prevent recurrence:** purge private keys from CI/images/logs, fix issuance/secret permissions, tighten identities, and add negative tests.

**Short TTLs cannot cure a compromised CA**, nor guarantee all old connections closed. Combine access blocking, trust replacement, session cleanup, and investigation.

## 20. Pre-Production Acceptance Checklist

### Network Flows and Encryption

- [ ] Mapped **every hop**: ingress, gateway, service mesh, Pod, node, database, egress.
- [ ] Every protected hop uses TLS/mTLS or appropriate encryption; plaintext segments are never labeled end-to-end.
- [ ] Clients verify CA chain **and hostname/SAN**; zero `-k`/insecure-skip-verify flags.
- [ ] TLS 1.3 preferred, safe TLS 1.2 where needed; weak protocols/ciphers removed.
- [ ] No unguarded HTTP ports/debug routes bypass policies on sensitive workloads.
- [ ] For gRPC, HTTP/2 ALPN and proxy routing tested.

### Identity, CA, and Authorization

- [ ] Issuers/trust roots have owners, scoped signing rights, and trusted distribution channels.
- [ ] CA private keys absent from images, Git, ConfigMaps, CI logs, and business Pods.
- [ ] Leaf certs carry appropriate SAN, EKU, validity, and file permissions; private keys belong strictly to each workload.
- [ ] Automated issuance/rotation exists via issuer/mesh/SPIFFE; controls govern who can request which identity.
- [ ] mTLS servers **verify client certs** and bind identities to explicit AuthorizationPolicies/ACLs.
- [ ] Unlisted principals and over-privileged requests are rejected even with valid certs.
- [ ] Trust domains, namespaces/service accounts, and SPIFFE IDs cleanly designed.
- [ ] End-user JWTs, workload mTLS identities, and RBAC/resource authorization are cleanly separated.

### Kubernetes and Mesh

- [ ] NetworkPolicy/default-deny verified by behavior, not manifest presence alone.
- [ ] Mesh `STRICT` mode enforced across intended scope; ingress/egress and unmeshed workloads audited.
- [ ] Plaintext app→sidecar vs. inter-proxy mTLS boundaries clearly distinguished if applicable.
- [ ] Secrets/RBAC/encryption at rest controlled; client private keys never mounted into other Pods.
- [ ] Sidecars, init containers, gateways, and other nodes/clusters included in communication inventory.
- [ ] Config updates/trust rotations include automated rollout/reload and controlled rollback.

### Evidence and Operations

- [ ] Positive test: valid CA, SAN, client cert, and authorized identity → PASS.
- [ ] Negative test: missing cert, wrong CA, wrong SAN, wrong identity, unauthorized action → DENY.
- [ ] Alerts configured for nearing expiry, issuance/renewal failures, handshake failures, and anomalous authz denials.
- [ ] Metrics track mTLS success rates, TLS handshake errors, trust mismatches, and plaintext traffic.
- [ ] Tested CA rotation with trust overlap and recovery drills.
- [ ] Runbooks exist for key-exposure revocation/rotation and stale connection/session cleanup.
- [ ] Integrated with image security, registry, ServiceAccount, container privilege, and runtime monitoring.

## 21. Self-Check Questions

1. What is the difference between "TLS connecting to a server" and "mTLS between two services"?
2. Why must a client verify **hostname/SAN** in addition to a valid CA chain?
3. If Nginx enables `ssl_verify_client on`, is a client with a valid-CA cert automatically authorized to call the refund API?
4. Does enabling WireGuard CNI prove `checkout` is the workload calling `payments`?
5. If TLS terminates at ingress while the backend uses HTTP, can the full path be called end-to-end TLS?
6. Why does a SPIFFE ID need an issuer and workload attestation rather than a self-declared URI SAN?
7. When a cert inside a Kubernetes Secret changes, why can Nginx or an app continue serving the old certificate?
8. A client using `curl -k` gets HTTP 200; what does that test prove and what does it **not** prove?
9. Why must NetworkPolicy and AuthorizationPolicy accompany TLS/mTLS?
10. When a CA private key is compromised, is rotating one server leaf certificate enough?

**Answer key:** (1) one-way requires only server cert, mTLS also requires client cert; (2) a trusted chain alone does not guarantee the intended target name; (3) no, principal and action authorization are required; (4) no, node encryption differs from service identity; (5) no; (6) issuer must attest the workload owns the identity; (7) processes cache TLS contexts and need reload; (8) proves an endpoint responded, not peer identity; (9) filters flows and enforces identity/action permissions at distinct layers; (10) no, trust must be replaced and all affected certs and sessions evaluated.

## 22. References and Further Reading

Standard references for real-world deployment (choose versions matching your live infrastructure):

- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — protocol, handshake, data protection, and usage limits.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — TLS configuration and verification principles.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — filtering traffic by Pod/namespace/port; not an encryption mechanism.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — access controls and lifecycle for secret data.
- [SPIFFE specification and SPIRE](https://spiffe.io/) — workload identity, SPIFFE IDs, and X.509-SVIDs.
- [Istio: Security / Authentication and Authorization](https://istio.io/latest/docs/concepts/security/) — mTLS, identities, and authorization policies in a service mesh.
- [OpenSSL s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/) and [OpenSSL s_server manual](https://docs.openssl.org/master/man1/openssl-s_server/) — TLS inspection command behavior.

The labs use short-lived test certificates and convenient image tags; real deployments must review trust roots, policies, tool versions, secret distribution, and pinned image digests.

## 23. Key Takeaways

**"Encrypted" does not mean "authenticated the right peer", and "authenticated" does not mean "authorized".** In container networks, determine whether each hop has TLS protection, verify certificate chains and SANs, use mTLS when both workloads require identification, and enforce authorization by principal and operation. CA/issuer governance, private key protection, and rotation determine trust boundary durability; NetworkPolicy, service mesh, CNI encryption, and app TLS **complement rather than replace** one another. Consider a system compliant only after testing **both successful and rejected paths**, backed by monitoring and key/identity compromise runbooks.
