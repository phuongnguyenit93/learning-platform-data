# Mutual TLS in Service Communication

## 1. What is mTLS and what problem does it solve?

In a multi-service system, API A may call API B, a worker calls a database, a certificate-signing service calls KMS, and a gateway connects to external services. These flows cross **trust boundaries**: processes and networks do not necessarily share owners, configurations, protections, or privileges. Simply reaching the internal network **does not prove** a caller is an authorized service.

**Mutual TLS (mTLS)** is the use of TLS so that **both ends of a connection authenticate each other's certificates**. The server proves its identity to the client as in standard TLS; the client also presents its certificate for the server to verify. Simultaneously, the TLS session establishes a channel protecting confidentiality and integrity per the negotiated protocol and configuration.

Examples in a learning platform:

- `Grade API` calls `Enrollment Service` to check instructor–class relationships.
- `Certificate Issuer` calls a completion verification service and KMS.
- `Notification Worker` receives jobs from another service.
- `Report Worker` accesses a database and a restricted reporting API.

If a service checks only "did the request come from a cluster IP," a compromised workload or misconfigured route can impersonate another service. **mTLS lets the receiver verify the partner workload's identity via properly issued and trusted certificates**, rather than relying solely on network location.

However, a successful mTLS connection **does not mean** the caller may view every student's grades, issue arbitrary certificates, or alter IAM. That is the boundary between **connection authentication** and **business action authorization**.

> **Core principle:** mTLS answers "which principal is at the other end of this connection according to trusted PKI?"; application policy must still answer "which actions may that principal perform on which resources in which context?"

### 1.1. Learning objectives

After this lesson, learners can:

1. Describe differences between one-way server-authenticated TLS and mTLS, and the certificate verification steps during connection setup.
2. Separate **service/workload identity**, user identity, certificate identity, caller privilege, and resource permissions.
3. Design **trust roots, CAs, SANs, EKUs, certificate issuance, private-key storage, rotation, and revocation** along trust boundaries.
4. Identify **which hops** mTLS actually covers, especially with API gateways, reverse proxies, sidecars, service meshes, databases, or egress proxies.
5. Select TLS/mTLS policies, service identity allowlists, authorization, and failure behaviors in zero-trust architectures.
6. Test certificate spoofing, expired/unknown certificates, wrong identities, downgrades, bypasses, revocation, connection reuse, and cross-tenant access.
7. Evaluate benefits, limitations, operational costs, and residual risks prior to deployment.

This lesson belongs to the **Secure communication** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: applying least privilege, secure defaults, defense in depth, and fail-secure behavior; identifying trust boundaries, reducing attack surfaces, and analyzing architectural decisions before implementation.

## 2. Comparing standard TLS and mutual TLS

| Aspect | Standard server-authenticated TLS | Mutual TLS |
| --- | --- | --- |
| **Server authentication** | Client verifies server cert and name/identity per config | Still mandatory: client must verify server. |
| **Client auth via TLS cert** | Not required | Server requires and verifies client certificate. |
| **Channel confidentiality/integrity** | Yes, when TLS operates properly | Yes, with corresponding TLS properties. |
| **Proven identity** | Server identity per SAN/PKI | Both identities per certificates/PKI. |
| **Record-level authorization** | Not included | **Still not included**; needs business AuthZ. |
| **Certificate management** | Primarily server certs/identities | Must also issue and rotate certs/keys for client workloads. |
| **Operational risks** | CA trust, hostnames, expiry, TLS termination | Adds client cert lifecycle, trust domains, service policies, and rotation. |

### 2.1. A "client" in mTLS can be a service

In TLS terminology, the **client** is whichever side initiates the connection—not necessarily a browser or end user. `Grade API` is a TLS client when calling `Enrollment Service`, yet acts as a TLS server when receiving requests from another service. One workload can hold both roles on different connections.

### 2.2. Certificates are conditional identity proof

An X.509 certificate binds a public key to identity attributes confirmed by a CA under an issuance policy. To accept it as proof in TLS, the verifier must check **the trust chain, validity period, purpose/key usage, expected identity, and status per policy**. Seeing a "signed" certificate is insufficient: an inappropriate CA, mismatched SAN, or leaked key changes trust entirely.

### 2.3. A secure channel does not guarantee trustworthy content

TLS protects data in transit **over the established connection**, not the correctness of business data. A valid JSON payload over mTLS can still carry a wrong `tenant_id`, unapproved commands, or malicious input. **Input validation, resource authorization, and domain state guards** remain mandatory.

## 3. How mTLS establishes a connection: conceptual model

Exact mechanics depend on TLS version, cipher suites, and session resumption. At the design level, a fresh connection typically includes these key steps:

1. **Client connects to endpoint** using the expected service address/name.
2. Both sides **negotiate TLS version and cryptographic parameters** in the handshake.
3. Server **presents its certificate chain**; client checks trust, name/identity, and validity conditions.
4. Server **requests a client certificate**; client presents its cert and proves possession of the matching private key during the handshake.
5. Server **verifies client chain and identity** per trust policy, EKU/purpose, and constraints.
6. Once the handshake completes, both sides exchange application data over the **established TLS channel**.
7. Application/service mesh layers enforce **appropriate authorization** for the principal and operation.

```mermaid
sequenceDiagram
    participant A as Grade API / TLS client
    participant B as Enrollment Service / TLS server
    participant CA as Trusted CA policy

    A->>B: TLS ClientHello + parameters
    B-->>A: ServerHello + server certificate + client cert request
    A->>A: Verify chain, SAN/identity, expiry, and policy
    A->>B: Client certificate + proof of private-key possession
    B->>B: Verify chain, EKU, identity, and policy
    Note over A,B: Handshake complete, protected channel established
    A->>B: Request: check enrollment (over mTLS)
    B->>B: AuthZ: may A call this operation? resource/tenant valid?
    B-->>A: Authorized response or rejection
```

This diagram **illustrates concepts only**, not the complete ordering of every TLS 1.2/1.3 message. In TLS 1.3, much of the handshake is encrypted and exchanged per version rules; do not infer plaintext transmission of fields from the diagram.

### 3.1. Proving possession of the private key

The party presenting a certificate must prove it can use the matching private key per protocol, not merely send a public cert file. Therefore, secure private-key management is **central to identity**.

### 3.2. Both directions must be verified

If the server checks client certs yet the client sets `insecureSkipVerify`, `verify=false`, or accepts wrong server identities, the client can send data to a spoofed endpoint. That is **not a secure mTLS configuration** even though the server demands client certs.

### 3.3. One connection can carry many requests

HTTP keep-alive, HTTP/2, or gRPC can reuse one TLS session for many RPCs. TLS peer identity is **the connection/workload identity**, not the end-user identity of individual requests. If `Grade API` serves both A and B over one connection to `Enrollment Service`, authenticating `Grade API` via mTLS **does not replace** separate authorization for A's and B's requests.

## 4. Threat model: what does mTLS defend against, and what does it not?

| Threat | How does mTLS help? | Remaining conditions/limits |
| --- | --- | --- |
| On-path observer/tamperer | TLS protects confidentiality and integrity of app data on the hop | Only when peer validation and TLS actually apply on that path. |
| Endpoint spoofing Enrollment Service | Client verifies server cert and expected identity | Bad CA/SAN checks still permit wrong connections. |
| Another workload impersonating Grade API | Server requires trusted client certificate/identity | Overly broad CA issuance or shared roles break isolation. |
| Authenticated service calling unauthorized operations | mTLS identifies the calling service | **Needs AuthZ** by action/resource; mTLS does not block automatically. |
| Compromised service leaking/using its private key | Attacker can act within that identity's scope | Needs key isolation, rotation/revocation, workload containment, least privilege. |
| SQL injection/BOLA/IDOR in payloads | TLS protects data in transit | Does not stop malicious input or unauthorized object access. |
| Data written to logs, caches, brokers, backups | Does not protect copies leaving the TLS channel | Needs encryption at rest, permissions, retention, log minimization. |
| Replay of messages stored in queues | TLS protected the hop when transmitted | Needs job authorization, nonces/revisions, dedup, idempotency. |
| TLS termination at proxy | Protects client–proxy hop and downstream if configured | **No implicit end-to-end TLS** across proxies; must verify next hop. |
| Compromised CA or control plane | Can mint forged trusted identities | Protect CA, segment trust domains, monitor, plan revocation. |

### 4.1. Assets and consequences to protect

Before mandating mTLS everywhere, identify assets: student records, grades, IAM change privileges, private signing keys, report data, backups, and availability. Answering **which services and side effects a compromised low-privilege workload can reach** matters more than counting connections using TLS.

### 4.2. Defense in depth instead of "mTLS solves everything"

An architecture can combine:

- mTLS verifying peer identities and protecting connections.
- Network policies/egress limiting which services can reach where.
- Service policies permitting **exact caller identities, actions, and resources**.
- Database/KMS grants limiting what side effects a workload can cause.
- Input validation/parameterization controlling untrusted data.
- Audit/metrics detecting unusual identities, permissive modes, and certificate failures.

These layers add distinct value; **three proxies trusting the same overly broad CA** do not automatically create three independent boundaries.

## 5. Identifying the real identity inside a certificate

In service communication, be explicit about **what a certificate represents**. A cert may represent a DNS endpoint, workload/service identity, or internal PKI principal.

### 5.1. Subject Alternative Name (SAN)

Modern TLS identities are typically checked in the X.509 **Subject Alternative Name**:

- **DNS SAN:** `grades.service.internal`, used when clients expect a specific DNS name.
- **URI SAN:** such as a SPIFFE ID, expressing workload identity in supporting systems.
- **IP SAN:** when connecting by IP address under matching IP SAN verification policies.

Avoid using Common Name (CN) instead of SAN checks or accepting overly broad wildcards for "operational convenience."

### 5.2. EKU and intended usage

**Extended Key Usage (EKU)** can restrict a certificate's purpose, typically `serverAuth` and `clientAuth`. Verifiers must enforce suitable constraints per platform and trust policy. A certificate issued for a TLS server **must not be accepted by default as a client identity** at high-privilege services.

Other extensions—Basic Constraints, Key Usage, path length, and policy constraints—also participate in chain checks. A leaf cert must never be treated as a CA simply because its name resembles one.

### 5.3. Identity does not equal IP address or deployment name

Pod IPs change on rollouts; one service DNS name can resolve to many workloads; a Kubernetes namespace does not prove principal authority. Choose **stable, task-aligned identifiers backed by an authoritative issuer**, then authenticate them via certificates.

### 5.4. Distinguishing three identity layers

| Identity | Example | Purpose |
| --- | --- | --- |
| **Connection peer identity** | `spiffe://learning.example/ns/prod/sa/grade-api` | Proves partner workload on connection per trust policy. |
| **Initiating user identity** | Instructor `teacher-17` | Verifies business permissions on class/tenant and action. |
| **Effective execution identity** | `export-worker-prod` with DB read role | Limits technical privileges touching databases, storage, KMS. |

A single request may require all three. **Never replace user permissions with Grade API holding a valid certificate.**

## 6. SPIFFE/SPIRE and workload identity in service meshes

In some ecosystems, **SPIFFE** provides workload naming conventions. Example:

```text
spiffe://learning.example/ns/prod/sa/grade-api
spiffe://learning.example/ns/prod/sa/enrollment-service
spiffe://learning.example/ns/prod/sa/certificate-issuer
```

These are **illustrative IDs**, not implying every system automatically mints IDs matching this exact namespace/service-account string. Workload-to-ID mapping depends on the controller and issuance policy.

### 6.1. SPIFFE ID and SVID

- **SPIFFE ID:** URI-formatted identifier within a trust domain.
- **X.509-SVID:** X.509 certificate and matching key carrying a SPIFFE ID in the URI SAN, used to authenticate workloads over TLS where supported.
- **JWT-SVID:** SPIFFE token format with distinct semantics, not an X.509 client certificate for mTLS.
- **SPIRE:** a common implementation registering, attesting workloads, and issuing SVID identities; **not the sole mandatory component** for using SPIFFE.

### 6.2. Trust domains and trust relationships

An ID `spiffe://learning.example/...` is not trustworthy simply because the string looks like SPIFFE. The verifier must hold the **appropriate trust bundle/CA** and policy accepting that trust domain. When connecting multiple trust domains, configure explicit federation/trust; never auto-accept all domains or any cert with a URI SAN.

### 6.3. Separating identities by workload and environment

`certificate-issuer-prod` must not share an identity with `preview-worker-dev` or `notification-worker-prod`. If all share one `platform-service` SVID/credential, mTLS only confirms "belongs to platform," unable to isolate **roles with vastly different impact**.

Granular identities enable policies like "Grade API may call Enrollment read endpoints" and "Preview Worker may not call Issuer/KMS," though they do not stop **a compromised principal from abusing its own valid credential within its granted scope**.

## 7. PKI and trust roots: who has authority to issue identities?

mTLS runs atop **Public Key Infrastructure (PKI)**: certificate issuance, chain signing, trust root distribution, private-key management, rotation, and incident response.

```mermaid
flowchart TD
    ROOT["Protected root CA / trust anchor"]
    ICA["Scoped issuing CA"]
    REG["Workload registration / attestation"]
    GRADE["Grade API certificate + key"]
    ENROLL["Enrollment certificate + key"]
    ISS["Certificate Issuer certificate + key"]
    V["Peer validation + authorization"]

    ROOT --> ICA
    REG --> ICA
    ICA --> GRADE
    ICA --> ENROLL
    ICA --> ISS
    GRADE --> V
    ENROLL --> V
    ISS --> V
```

This diagram is conceptual. Real deployments may keep roots offline, use intermediate CAs, managed CAs, or other workload identity issuers. **The certificate issuance path is a trust boundary just as critical as the request path.**

### 7.1. Choosing trust anchors by required trust scope

If dev, staging, and production all share one CA and servers accept any leaf from it, a leaked dev credential could impersonate a broadly trusted principal under lax policy. Separate **trust domains, issuing CAs, or identity verification policies** based on risk and operations.

Each service does not need its own root CA. The goal is **explicit issuance authority and acceptance constraints**, not creating complex PKI without adding security properties.

### 7.2. Binding issuance to real workloads

The CA or registration authority must verify the requester actually owns the requested identity. An `issue_cert(subject_from_request)` API without workload checks enables **certificate impersonation** even when TLS works properly.

Verify:

- Only authorized principals can request certificates for an identity.
- Workload → identity registration/attestation has owners, reviews, and audits.
- CSRs/public keys/certificates comply with key strength, SAN, EKU, and lifetime policies.
- Credentials cannot be issued across environments or namespaces out of scope.
- Privileges to alter CA policies/trust bundles reside in a protected control plane.

### 7.3. Protecting root and issuing CAs

A compromised CA signing key allows forging certificates trusted across the system. Protect CAs with least privilege, approval workflows, suitable key protection, audits, secure backup/recovery, and trust-replacement plans. Systems must plan to **rotate trust anchors upon suspected CA compromise**, not merely leaf certificates.

## 8. Checking the server certificate: beyond "TLS handshake succeeded"

On the client side, verify **the exact endpoint you intend to call**. Key points:

1. Trust chain leads to an accepted CA/trust anchor for the use case.
2. Certificate is within validity dates and matches key usage/EKU/policy.
3. Identity in SAN matches the **expected DNS name or workload identity**, not just "some CA signed it."
4. When using SNI, ALPN, or proxy routing, configs match the intended endpoint; **SNI alone does not prove identity**.
5. Status/revocation checks follow platform policy and capabilities.
6. Never disable verification in production on certificate errors.

### 8.1. A common design bug

```python
# VULNERABLE pseudocode, never run in production.
response = http_client.get(
    "https://enrollment.internal",
    verify=False,
)
```

Setting `verify=False` or equivalents drops an essential control: **the handshake can no longer confirm the right server**.

### 8.2. Do not trust every certificate under an overly broad root

Even with a valid chain, a cert for `preview-worker` must not authenticate `enrollment-service` by default. Beyond chain checks, enforce **expected peer identity** per policy (DNS SAN or URI SAN + proper mapping).

### 8.3. Certificate pinning is not a default solution

Pinning leaf certificates can break connectivity on rotation, CA changes, or disaster recovery; overly broad pins add little value. Where pinning is needed, build update lifecycles and backup pins. Many internal systems rely on **accurate CA trust and workload identity authorization** rather than fragile custom pinning.

## 9. Checking client certificates: mTLS does not grant API permissions

On the server side, require client authentication as policy dictates (never "request certificate yet allow anonymous"). The server validates chain, purpose, lifetime, and **caller identity**. Next, **application/service policy** evaluates what that caller may do.

### 9.1. Three layers to separate

```text
Network reachability
  -> Is there a TCP path to the service?

TLS mutual authentication
  -> Which identity does the peer hold a valid credential for?
  -> Did server/client verify chain and expected identity?

Authorization at service boundary
  -> Which operations may this identity invoke?
  -> Are resource/tenant/state/approval valid?
  -> Does the executing workload hold least privilege?
```

If mTLS is present yet `POST /internal/certificates/sign-any` accepts raw payloads from **any workload with a cert from a shared root**, you still have a **confused deputy**: the callee exercises powerful signing privileges for an unauthorized caller.

### 9.2. Example service identity policy

| Verified caller identity | Callee / operation | Expected outcome |
| --- | --- | --- |
| `grade-api-prod` | Enrollment `GetAssignments` | ALLOW if service permission and resource scope match. |
| `notification-worker-prod` | Enrollment `GetAssignments` | DENY if task does not need that data. |
| `preview-worker-prod` | Certificate Issuer `Issue` | DENY even with a valid client certificate. |
| `certificate-issuer-prod` | KMS `Sign` on specific key | Only when KMS grants allow; Issuer still checks business job. |
| `grade-api-dev` | Production Grade DB | DENY by environment/trust policy. |
| `report-worker-prod` | Grade DB `SELECT` per job | May ALLOW within job scope and DB grants; no `UPDATE`. |

### 9.3. Authenticated connections can still carry unauthorized commands

Every RPC/HTTP request needs input and permission validation. `tenant_id` or `is_admin=true` in the body **never becomes authority** simply because the request arrived over mTLS. For user-contextual data, the service needs proof of user/delegation matching the action and resource.

## 10. From certificate identity to application principal

Applications rarely parse X.509 in every handler. A TLS terminator, reverse proxy, or sidecar may inject peer identity into a **trusted-source request context**.

### 10.1. Danger of self-asserted headers

```text
Bad:
  POST /internal/publish
  X-Verified-Client: certificate-issuer-prod
  X-Tenant: school-A

Backend:
  if X-Verified-Client == "certificate-issuer-prod":
      execute()
```

If a caller can send this header directly over an unprotected path, identity is **spoofed**. A header named `Verified` creates no verification.

### 10.2. Contract when using a TLS proxy

- The proxy/sidecar actually verifies the peer's certificate and identity from TLS.
- The backend **has no direct path** letting callers self-assert trusted identity, or the backend authenticates the proxy/context on its own channel.
- The proxy strips/regenerates reserved headers; verify the proxy–backend connection or boundary.
- Identity → application principal mapping is explicit, never confusing `spiffe://...` with a user role or tenant.
- Policies apply to **verified identity** and operation, not IP source alone.
- When the proxy fails or omits identity, the backend never defaults to `system-admin`.

### 10.3. Do not confuse a certificate with end-user identity

If `Grade API` serves 10,000 users, all their requests share the `grade-api-prod` identity on the connection to Enrollment Service. Enrollment must know **which user the request is for** via designed authenticated context/delegation, or evaluate the scope granted to Grade API. Never write "trusted service → allow all users."

## 11. mTLS with gateways, sidecars, and service meshes: which hops are protected?

In multi-proxy architectures, "mTLS enabled" is easily misunderstood. TLS protects the **connection between two TLS endpoints**, not automatically across termination points.

```mermaid
flowchart LR
    APP1["Grade API process"]
    PROXY1["Outbound sidecar"]
    NET["Cluster network"]
    PROXY2["Inbound sidecar"]
    APP2["Enrollment process"]

    APP1 -->|"local hop: verify protection"| PROXY1
    PROXY1 -->|"mTLS workload identities"| NET
    NET --> PROXY2
    PROXY2 -->|"local hop: verify protection"| APP2
```

With a service mesh sidecar, network links between proxies can use mTLS, yet **APP → sidecar** and **sidecar → APP** are not automatically protected by separate mTLS. Evaluate local hops under process/pod isolation, socket permissions, traffic interception, local-network threat models, and runtime hardening.

### 11.1. Termination and origination

- **TLS termination:** proxy receives and decrypts TLS, then forwards data to another hop.
- **TLS origination:** proxy initiates a new TLS connection to upstream.
- **TLS passthrough:** proxy forwards the TLS stream without decrypting application content, depending on routing mode.

A path `Internet → Gateway (TLS) → API (plaintext)` is not end-to-end TLS. If the Gateway → API hop carries risk, protect or constrain it—e.g., via re-encryption/mTLS and network policies.

### 11.2. Distinguishing mesh mTLS from application-level mTLS

A service mesh can perform mTLS without application code loading certificates directly. This streamlines rotation and uniform policies, yet **does not turn TLS into end-to-end identity inside the application process** once terminated at the sidecar. Applications must receive trusted context and enforce checks in the right places.

### 11.3. A mesh does not replace authorization

Even when A–B traffic runs over mTLS, B must distinguish `GetCourseCatalog` from `GrantAdminRole`. Mesh policies can block identity A from calling B or specific paths/methods if supported, whereas rules like **does this instructor own class L** normally require domain/service authorization.

## 12. Strict, permissive, and plaintext fallback

Many platforms/service meshes offer mandatory mTLS or **permissive** modes to assist migration, plus configs allowing plaintext on certain paths.

### 12.1. Risk when permissive becomes a permanent default

If a service accepts both mTLS and plaintext, callers can pick a path **presenting no client certificate**. When application policies allow "unidentified internal callers" or default to high-privilege principals, mTLS becomes cosmetic.

- **Migration phase:** permissive mode may be acceptable for a controlled period.
- **Target state:** sensitive services should require peer identity on all protected paths, with explicitly designed exceptions.
- **Evidence:** measure plaintext connection counts, sources, and paths; confirm no direct-origin/admin port bypasses.
- **On incompatibility:** never disable certificate verification in production "to make it work."

### 12.2. Service mesh and ingress/egress

Internet ingress may use server-authenticated HTTPS, user AuthN, and separate policies; **not every browser holds a client certificate**. Behind ingress, the gateway can use workload mTLS to call backends, while backends still require trusted user/delegation context.

Egress to external partners may require dedicated client certificates per partner agreement. **Never reuse internal workload CAs/certs across external providers**; isolate trust roots, key scopes, rotation, and contracts per integration.

### 12.3. Health checks and bootstrap

Probes or control planes may use dedicated paths, yet those paths must never allow calling privileged business endpoints without authorization. If health checks need exceptions, scope them strictly to exact operations and trusted sources; never leave `/internal/*` unguarded because "probes lack certs."

## 13. Sample code: intentional mTLS design in Go

Using Go's standard TLS library to express both ends. This is an **illustrative configuration sketch** assuming certs/keys and CAs were securely provisioned; it omits workload attestation, rotation, business authorization, and full production error handling.

### 13.1. Server requiring and verifying client certificates

```go
// Configuration sketch. CA pool must come from a governed source.
serverCert, err := tls.LoadX509KeyPair("server.crt", "server.key")
if err != nil { return err }

clientCA := x509.NewCertPool()
if ok := clientCA.AppendCertsFromPEM(trustedClientCABundle); !ok {
    return errors.New("no trusted client CAs loaded")
}

serverTLS := &tls.Config{
    MinVersion:   tls.VersionTLS13,
    Certificates: []tls.Certificate{serverCert},
    ClientCAs:    clientCA,
    ClientAuth:   tls.RequireAndVerifyClientCert,
}

// Use serverTLS in HTTP/gRPC server.
// Crucial: verifying client cert chain is not enough to allow all RPCs.
// Handlers/mesh policies must authorize identity per operation.
```

`tls.RequireAndVerifyClientCert` demands a valid client certificate against the configured checks/CAs. Yet if **all workloads under the same CA** can present certs and the server skips specific identity checks, services lacking business permission can still call the API.

### 13.2. Client verifying server and presenting its own certificate

```go
// Client configuration sketch.
clientCert, err := tls.LoadX509KeyPair("client.crt", "client.key")
if err != nil { return err }

serverCAs := x509.NewCertPool()
if ok := serverCAs.AppendCertsFromPEM(trustedServerCABundle); !ok {
    return errors.New("no trusted server CAs loaded")
}

clientTLS := &tls.Config{
    MinVersion:   tls.VersionTLS13,
    Certificates: []tls.Certificate{clientCert},
    RootCAs:      serverCAs,
    ServerName:   "enrollment.service.internal",
}

// Use clientTLS in HTTP transport / gRPC credentials.
// Never use InsecureSkipVerify in production.
```

`ServerName` here illustrates **DNS SAN verification** for the endpoint. If certificates use **URI SAN/SPIFFE identities** rather than DNS SANs, you need an identity verification mechanism implemented by the library/mesh and reviewed—**never simply put a SPIFFE URI into `ServerName` expecting Go to treat it as DNS**.

### 13.3. Post-handshake permission evaluation remains required

```python
# Application-layer pseudocode; peer_identity comes from a trusted TLS context.
def get_student_grade(request):
    peer = trusted_tls_context.verified_peer_identity(request)
    if peer is None:
        raise Unauthorized()

    if not service_policy.allows(peer, "grades:read"):
        raise Forbidden()

    actor = verify_user_delegation_or_workflow_authority(request)
    grade = load_authoritative_grade(request.path["grade_id"])

    if business_policy.evaluate(
        actor, action="grades:read", resource=grade
    ) != "ALLOW":
        raise Forbidden()

    return only_authorized_grade_fields(actor, grade)
```

`verified_peer_identity` must derive strictly from real TLS outcomes or a proxy context unforgeable by design. A client-sent HTTP header **is not equivalent**.

## 14. Certificate lifecycle: issuance, distribution, rotation, expiry

mTLS treats certificates and keys as living identity mechanisms, not "create once and forget." Operational processes must cover:

```mermaid
flowchart LR
    REG["Register/attest workload"]
    ISSUE["Issue scoped certificate"]
    USE["Use via TLS / validate peer"]
    ROT["Rotate certificate and key"]
    RET["Retire previous credential"]
    INC["Incident revoke/replace trust"]

    REG --> ISSUE --> USE --> ROT --> RET
    USE -.-> INC
    ROT --> USE
```

### 14.1. Certificate lifetime

Short-lived certs narrow the window a leaked credential stays trusted, yet require reliable automated issuance/rotation. Long-lived certs reduce rotation churn yet widen exposure and easily get forgotten.

No single TTL fits every system. Weigh **automation reliability, clock skew, trust-bundle propagation lag, CA availability, long-lived connections, and revocation demands**.

### 14.2. Rotation is more than swapping a file on disk

Workloads may cache TLS configs/certificates in memory or connection pools. Replacing a cert file does not guarantee live sessions update automatically. Rotation plans must consider:

- How processes/sidecars reload new certs without unexpected disruption.
- Overlap windows so both sides accept required roots/intermediate keys.
- How to verify workloads actually serve new keys/certs.
- How long **existing connections** stay open and when to reconnect.
- Controlled rollback if a new cert has wrong SAN/EKU/policy.
- Retiring old leaves/keys and wiping unused secrets.

### 14.3. Revocation is harder than "deleting a file"

Revoking a certificate can use CRL, OCSP, or other mechanisms per PKI/TLS stack; in service-to-service systems, very short-lived certs and identity policies/CA rotation are also common strategies. **Never assume every TLS library automatically checks CRL/OCSP or revokes leaves instantly.**

Define coverage:

- Expired leaf: new sessions fail if clocks and chains are checked properly.
- Suspected leaf compromise: execute revocation strategy, issue new credentials, and block attacker reuse.
- Suspected CA/trust root compromise: may require replacing entire trust bundles/issuing authorities, not just leaf certs.
- Open connections: revoking a cert does not automatically tear down every active session.

### 14.4. Tying identity lifecycle to service lifecycle

When a service, operator, or environment is decommissioned, revoke certificate issuance rights and delete stale identity registrations. If a workload changes role, legacy identity policies must not retain wildcard grants.

## 15. Protecting private keys and credential issuance paths

A public certificate is not secret, yet its **private key** is a sensitive asset. Anyone able to use the key can impersonate the workload within certificate and trust policy limits.

### 15.1. Where keys risk exposure

- Source repositories, CI logs, and build artifacts.
- Container images or image layers containing static `.key` files.
- Environment variables, command lines, or debug dumps.
- Volume/secret mounts with overly broad read permissions.
- Backups/snapshots lacking access controls and retention bounds.
- Compromised containers/processes reading keys from memory/disk without proper isolation.
- Shared service accounts or sidecars allowed to mint certs for other workloads.

### 15.2. Controls matching platform capabilities

Consider workload identities, secret managers, automated cert issuers, service mesh SDS/secret delivery, protected key stores, or HSM/KMS where the threat model requires and tech supports it. Configure strict file/process/container permissions, volumes, and access controls.

Not every TLS private key fits inside an HSM across all proxies and TLS stacks; choices must fit real technology, latency, and ops. **Never claim "we use KMS" suffices** if workloads can still export keys or the control plane lets them mint impersonating certs.

### 15.3. Controlling certificate issuers as privileged services

A certificate-issuing workload can create identities trusted across many services. Issuance therefore needs separation of duties/policies, audits, subject/SAN limits, workload attestation, lifetimes, and anomaly monitoring. Review **who can issue identities to `certificate-issuer-prod`**, as that is a potent escalation path.

## 16. TLS versions, cipher suites, and compatibility

TLS protects data when using suitable versions, libraries, and configurations. In principle:

- Prefer **TLS 1.3** where ecosystems support it; TLS 1.2 may remain necessary under compatibility baselines with modern cipher suites and controls.
- Block deprecated TLS versions/weak algorithms outside approved security policies.
- Use mainstream, maintained TLS libraries configured per platform guidance.
- Never write custom handshake/encryption algorithms to "simplify mTLS."
- Verify certificate hostnames/identities, chains, expiry, and purpose; never disable verification in tests and carry it to prod.
- Configure ALPN/HTTP2/gRPC when needed, remembering **ALPN negotiates application protocols only**, never authorization.
- Set timeouts, connection limits, handshake rate limits, retries, and DoS controls.

### 16.1. TLS 1.3 0-RTT and replay

TLS 1.3 includes **early data (0-RTT)** in some configs, with replay characteristics to evaluate. If an app accepts early data, **non-idempotent or sensitive operations** must not assume "TLS encrypted means non-replayable." Either **disable 0-RTT** or enforce replay/idempotency controls matching the threat model and TLS stack capabilities.

Not every implementation enables 0-RTT by default. The lesson here: **connection encryption and action uniqueness are distinct guarantees**.

### 16.2. Cipher suite config does not replace role policy

A TLS 1.3 channel with strong crypto will happily serve `grant-admin` from an unauthorized caller unless the server enforces authorization. Security reviews must separate **transport security** from **resource-level security**.

## 17. mTLS with databases, brokers, and partner APIs

### 17.1. Service → database

Some databases/drivers support client certificate authentication or verified TLS. If a DB authenticates `grade-api-prod`, it knows the **database principal/connection identity** per config, yet still does not know whether the end instructor has access to `grade_id`.

Combine:

- TLS peer validation and client identity requirements where DB supports/requires it.
- Least-privilege DB roles per workload; avoid shared `db_admin`.
- Parameterized queries, tenant/resource scoping, and RLS where fitting.
- Connection pool management, session tenant context, and rollbacks.
- Conditional writes/version guards protecting data on state transitions.

### 17.2. Service → message broker

Producer/consumer connections to brokers can use mTLS to authenticate workloads; broker ACLs limit publish/subscribe per topic. Yet `approved=true` inside a message **does not become an authorization decision**. Workers must verify jobs/approvals/resources from authoritative sources.

Once messages rest in a broker, transport TLS ends at the broker. Data in topics, DLQs, replays, archives, and consumer storage needs separate access, retention, and encryption controls as appropriate.

### 17.3. Egress to external partners

Partners may require dedicated client certificates. Document clearly:

- Which partner certificate/CA is trusted and what identity the partner sees.
- Client verifies the **exact partner's** hostname/certificate.
- Partner trust roots/certs are **scoped to the use case**, never trusting all internal CAs or reusing shared credentials.
- Rotation, callback, incident response, and CA-change coordination policies.
- Business API permissions/scopes/tenants checked independently of handshake success.

Never hand internal private CA keys or multi-workload impersonation certificates to third parties.

## 18. Fail securely: when mTLS or PKI verification fails

Systems encounter expired certs, unknown CAs, mismatched SANs, clock drift, CA outages, revoked credentials, rotation races, and proxy errors. **Never silently fall back to plaintext or skip verification** to keep APIs up at all costs.

| Incident | Appropriate behavior | Dangerous behavior |
| --- | --- | --- |
| Missing/untrusted client cert | Reject path requiring mTLS | Accept anonymous and assign default service role. |
| Server SAN mismatches expected name | Halt connection or investigate config | `verify=false`, trust any endpoint under same CA. |
| Expired leaf cert | New sessions reject expired cert; rotate and monitor | Disable expiry checks or extend unreviewed certs. |
| Broken trust bundle or wrong trust domain | Reject unverifiable identity | Accept overly broad global root as a "quick fix." |
| CA/issuer unavailable | Use still-valid credentials per policy, restore issuance | Open plaintext or issue shared static keys. |
| Workload identity revoked | Enforce defined revocation/rotation/session policy | Honor stale permissions indefinitely across pools/caches. |
| Proxy omits peer identity | Backend infers no high-privilege identity | Trust self-asserted `X-User-Role: admin`. |
| Policy service does not return `ALLOW` | Deny sensitive action or return unavailable | Treat "TLS verified" as a replacement permission. |
| DB/broker mTLS fails | Avoid unauthenticated paths if policy requires protection | Fall back to plaintext `tcp://` or admin account. |
| Excessive retries/handshakes | Rate-limit/backoff and investigate config error | Retry storm exhausts cluster resources. |

### 18.1. Defining intentional exceptions

Public endpoints or probes may not require client certificates, yet must have **separate policies and network boundaries**. An exception for `GET /health` must never accidentally open `POST /internal/issue-certificate`.

### 18.2. Do not turn availability into a reason to open access

When PKI loses availability, classify which services may run on still-valid certs/connections per policy, which must pause, and where rollback/renewal paths sit. **Never promise incidents will never affect SLOs** without verified redundancy.

## 19. Case study: Grade API, Enrollment, and Certificate Issuer

### 19.1. System and trust boundaries

A learning platform includes:

- **Student/Teacher Portal:** calls public APIs over HTTPS with user authentication.
- **Grade API:** checks instructor permissions on class/tenant, processes grades.
- **Enrollment Service:** supplies student–class and instructor–class relationships.
- **Certificate Issuer:** issues certificates for approved jobs; holds KMS Sign permissions.
- **Notification Worker:** sends notifications, needs no signing privilege.
- **DB/KMS/Broker:** protected resources with separate infrastructure permissions.
- **Service mesh:** transports traffic between workloads over mTLS when properly configured.

```mermaid
flowchart TD
    PORTAL["Portal / user authentication"]
    GATE["Gateway: public HTTPS"]
    GRADE["Grade API / workload G"]
    ENROLL["Enrollment / workload E"]
    JOB[("Approved certificate job")]
    ISS["Certificate Issuer / workload I"]
    KMS["KMS Sign: restricted key"]
    NOTI["Notification Worker / workload N"]
    DB[("Grade database")]
    AUD[("Audit / telemetry")]

    PORTAL --> GATE --> GRADE
    GRADE <-->|"mTLS G–E + AuthZ"| ENROLL
    GRADE -->|"Authorized job"| JOB
    JOB --> ISS
    ISS -->|"mTLS hop + key policy"| KMS
    JOB --> NOTI
    GRADE -->|"mTLS/database role as supported"| DB
    GRADE -.-> AUD
    ISS -.-> AUD
```

Diagram shows **target** hops. Real mTLS on every hop must be verified in practice; managed KMS may use TLS with workload/IAM auth rather than X.509 client certs depending on the provider. Never assume all KMS APIs share the mesh's exact mTLS model.

### 19.2. Flawed initial design

1. `Enrollment Service` accepts any client cert from a shared CA without checking identity/operation.
2. `Grade API` checks only `role=teacher` without verifying class/tenant permission.
3. `Certificate Issuer` exposes `POST /internal/sign` accepting arbitrary `key_id` and payload.
4. `Notification Worker` shares an identity with Issuer, enabling it to call signing endpoints.
5. Mesh runs in permissive mode; a direct-origin route still accepts plaintext.
6. Proxy injects `X-Service-Identity`, yet backend fails to strip caller-sent headers on direct requests.
7. Certificates have very long lifetimes with no rotation or compromise plan.
8. Logs print raw PEM private keys to debug TLS startup failures.
9. When certificates expire, deployments add `verify=false` on clients.

**Threat model conclusion:** having mTLS in some spots fails to stop confused deputies, cross-tenant access, or identity spoofing via bypass paths.

### 19.3. Security objectives

> **OBJ-MTLS-01 – Peer identity:** every Grade ↔ Enrollment hop and internal hop classified as sensitive must use peer-authenticated connections matching expected trust domain and identity. Workloads lacking trusted identities or using plaintext cannot invoke sensitive operations.

> **OBJ-MTLS-02 – Business authorization:** `Enrollment Service` serves only operations granted to the caller identity; Grade API still checks user/action/class/tenant rather than treating mTLS as business permission.

> **OBJ-MTLS-03 – Privileged execution:** only Certificate Issuer identity may sign with the right key under KMS/IAM; Issuer processes only authoritative jobs/payloads, rejecting raw "sign anything" calls from Notification Worker.

> **OBJ-MTLS-04 – Lifecycle and failure:** certs/keys have governed issuers and lifetimes with planned rotation/revocation; missing TLS/authorization proof never falls back to plaintext or `ALLOW`.

> **OBJ-MTLS-05 – Observable assurance:** runtime confirms active mTLS on sensitive hops, accurate peer identities, non-permissive policies outside exceptions, and zero key/credential leakage in logs.

### 19.4. Per-service permission matrix

| Peer identity | Target | Action | Decision |
| --- | --- | --- | --- |
| `grade-api-prod` | Enrollment | `enrollment:read-relations` in business scope | ALLOW after proper AuthZ. |
| `notification-worker-prod` | Enrollment | `enrollment:read-all` | DENY. |
| `preview-worker-prod` | Grade DB | Raw `UPDATE` | DENY at network/DB role. |
| `notification-worker-prod` | Certificate Issuer | `issue-any` | DENY; generic operation should not exist. |
| `certificate-issuer-prod` | KMS | `Sign` specific key | May ALLOW via key grants; job guard still mandatory. |
| `grade-api-dev` | Production Enrollment | Read/modify | DENY per env/trust policy. |
| Caller without client cert | Enrollment internal API | Any protected operation | Handshake/ingress rejects when mTLS is mandatory. |

### 19.5. Proposed design

- **Service identity:** each workload gets its own certificate/identity and privileges.
- **Trust roots:** production defines clear issuance/acceptance policies; never accept certs solely for sharing a CA without checking SAN and caller policy.
- **mTLS enforcement:** strict on required hops, no direct-origin mesh bypasses; exceptions enumerated and tested.
- **Business policy:** Enrollment verifies caller identity + action; Grade API checks user principal and resource/tenant.
- **Privileged service:** Issuer only runs `issue_approved_job(job_id)`, pulling payloads/keys from authoritative sources; narrow KMS grants.
- **Rotation:** automated cert issuance/renewal, expiry metrics, trust-bundle update checks, and CA compromise procedures.
- **Failure:** wrong SAN/expired cert/policy outage never becomes plaintext or allow; alerts and runbooks exist.
- **Observability:** audit actor–workload–operation–outcome; never record private keys, access tokens, or raw PII.

## 20. mTLS and service communication test matrix

Testing must cover **handshakes/certificates**, **routing/bypasses**, **authorization**, **lifecycle**, and **side effects**. Run in authorized test environments with synthetic identities and certs, never using production keys for testing.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| `MTLS-01` | Grade API with valid cert calls Enrollment with right identity | Handshake succeeds; valid operation processed per AuthZ. |
| `MTLS-02` | Client presents no cert when endpoint requires mTLS | Connection/operation rejected per config. |
| `MTLS-03` | Client presents cert from untrusted CA | Handshake rejected. |
| `MTLS-04` | Valid client cert with wrong workload identity | Peer policy denies sensitive operation. |
| `MTLS-05` | Client cert lacks required EKU/purpose | Rejected per verification policy. |
| `MTLS-06` | Expired or not-yet-valid client cert | New connections without valid proof rejected. |
| `MTLS-07` | Client calls endpoint serving wrong DNS/URI server cert | Client rejects unexpected peer. |
| `MTLS-08` | Server cert signed by right CA yet SAN belongs to another service | Client does not accept wrong identity. |
| `MTLS-09` | Client configured to skip verification in deployment check | Policy/config test catches and blocks. |
| `MTLS-10` | Dev workload tries calling production service | Trust/env/authorization boundary rejects. |
| `MTLS-11` | Preview Worker with valid client cert calls Issuer | Denied signing by identity/action policy. |
| `MTLS-12` | Notification Worker calls KMS `Sign` | IAM/KMS grants deny despite mTLS to proxy. |
| `MTLS-13` | Grade API user A accesses tenant B grades over mTLS | Business AuthZ blocks BOLA; no B data leaked. |
| `MTLS-14` | Request injects `X-Verified-Service` via direct-origin port | Header cannot forge identity/permission. |
| `MTLS-15` | Plaintext connection to strict-mTLS service | Cannot reach protected endpoint. |
| `MTLS-16` | Secondary route/port bypasses proxy/mesh | Regression test catches; zero unauthorized side effects. |
| `MTLS-17` | TLS termination at gateway, backend hop lacks policy protection | Architecture/deployment test exposes gap. |
| `MTLS-18` | Sidecar runs mTLS yet backend trusts self-asserted user role | Resource AuthZ rejects forged role. |
| `MTLS-19` | Issuing CA attempts to mint identity outside workload registration | Attestation/issuance rejects. |
| `MTLS-20` | Leaf cert swapped during normal rotation | New connections use new cert; no downtime outside SLO. |
| `MTLS-21` | Trust bundle swaps CA during overlap rollout | Valid peers keep connecting; old roots retired per policy. |
| `MTLS-22` | Workload credential revoked/suspected leaked | Connections/sessions/revocation handled per defined limits. |
| `MTLS-23` | Leaf expires while CA is unavailable | No plaintext/skip-verify fallback; clear telemetry. |
| `MTLS-24` | TLS 1.3 0-RTT enabled in test config | Non-idempotent actions reject early data per policy. |
| `MTLS-25` | Client uses legacy TLS/ciphers outside baseline | Rejected per configured baseline. |
| `MTLS-26` | Single TLS connection carries requests for two users/tenants | Workload cert never treated as user permission across both. |
| `MTLS-27` | Canceled job arrives over valid broker mTLS connection | Worker refuses execution via job/state authorization. |
| `MTLS-28` | Event retry/replay upon mTLS reconnect | Idempotency/job semantics hold; no duplicate side effects. |
| `MTLS-29` | Handshake error logging or debug enabled | Emits no private keys, tokens, or raw sensitive payloads. |
| `MTLS-30` | KMS/DB/Policy unavailable after successful handshake | Never `ALLOW`s or falls back to admin when missing rights. |
| `MTLS-31` | Service identity ACL or mesh mode altered during rollout | No permissive/bypass instances outside baseline appear. |
| `MTLS-32` | Valid end-to-end request over protected path | Right peer, right service/user AuthZ, right resource, audited. |

### 20.1. Check side effects too

An HTTP `403` proves nothing if the service already created a job, updated the DB, or sent a KMS sign command before denying. For negative tests inspect:

- Were any out-of-scope DB records read, returned, or modified?
- Were unauthorized events left in jobs/outbox/queues for later worker execution?
- Did KMS generate any unapproved signatures?
- Did caches/exports/logs leak other tenants' data or credentials?
- Did retries after TLS reconnect cause extra side effects?

### 20.2. Test per hop, not only declarative configs

A policy file stating `STRICT` does not prove traffic **actually passes through the proxy**; meshes can be bypassed via other ports, missing sidecar injections, or excluded workloads. Combine configuration tests, negative connections from unauthorized principals, live telemetry, and datapath inspection.

### 20.3. Test client and server identity independently

A server might require valid client certs while the client still disables server verification. Bidirectional testing must cover **unknown CA, wrong SAN, wrong EKU, expired cert, and expected identity mismatch**, not just one "client without cert" check. Both sides need proof they authenticate the right peer.

## 21. Operational observability and metrics for mTLS

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| **Protected-hop mTLS coverage** | Percentage of required hops actually using mTLS | A route/port remains plaintext. |
| **Peer identity authorization denials** | Caller had a cert yet wrong action/resource | Overly broad cert rights or workload probing out of scope. |
| **Certificate expiry window** | Remaining time before leaf/intermediate expiry | Certs risk simultaneous expiration. |
| **Rotation success / failure** | Ability to load and serve new credentials | Reload failure, stale certs lingering, restart storms. |
| **Handshake failure breakdown** | Unknown CA, SAN mismatch, expiry, EKU, protocol | Trust bundle drift, wrong identity, attack, or bad rollout. |
| **Permissive/plaintext connection count** | Detects unremoved fallbacks | Sensitive environment receiving unauthenticated traffic. |
| **Trust bundle / CA changes** | Who changed trust roots and when | Unexpected CA added or old root unretired. |
| **Service account / cert reuse** | Same credential appearing on multiple workloads | Shared identity violating least privilege. |
| **Unauthorized operation side effects** | Detects bypassed business AuthZ | DB/KMS actions occurring despite policy denials. |
| **Revocation propagation lag** | How long stale credentials/permissions remain accepted | Exceeds committed SLA after incidents. |
| **p95/p99 handshake/connection latency** | TLS cost, reconnects, and availability | Handshake storms or misconfigured pools. |
| **CA/identity service availability** | Ability to issue/renew workload identities | Outage risking mass cert expiration. |
| **Certificate/private-key exposure events** | Signals from secret scanning/ops | Keys appearing in logs/images/CI artifacts. |

### 21.1. Metrics do not replace security evidence

A dashboard reading "100% mesh mTLS" may measure only proxy traffic while direct-origin routes go uncounted. **Define the denominator** as every sensitive hop/entry path in the threat model, not just traffic already inside sidecars.

### 21.2. Tracking identity without leaking secrets

Logs should record **verified peer identity, target, action, decision, and error code** under access controls; avoid logging private keys, full raw certificate chains on every request, or tokens. Certificate fingerprints/serials can aid investigation while still requiring retention and linkage reviews.

### 21.3. Operational trade-offs

mTLS adds CPU/handshake latency, issuance/rotation overhead, and control-plane dependencies. Connection pooling, TLS session resumption, and proxy support can improve performance while requiring review of credential lifecycles, authorization freshness, and session handling. **Cost optimization must never remove peer verification or open production plaintext.**

## 22. mTLS anti-patterns to recognize

| Anti-pattern | Why it is dangerous | Remediation |
| --- | --- | --- |
| **mTLS = all permissions** | Valid peer identity does not prove business permission | AuthZ by service action, resource, and initiating actor. |
| **Trust CA but skip expected identity** | Cert of another service under the same CA is trusted | Check SAN/URI/DNS identity and caller allowlist. |
| **Accept any client certificate** | Any workload from a trusted CA can call high-privilege ops | Mandatory ClientAuth + exact identity/operation policy. |
| **Server verification disabled** | Client can be tricked into connecting to spoofed endpoints | Verify trust roots and server name/identity; fix PKI properly. |
| **Permissive forever** | Plaintext/anonymous routes bypass TLS policy | Time-bound migration, strict on sensitive hops, bypass tests. |
| **Gateway/sidecar = end-to-end encryption** | Hops post-termination can be plaintext | Map every TLS endpoint and protect every hop per threat model. |
| **Self-asserted header as identity** | Direct callers forge `X-Service-Identity` | Derive from verified TLS context/proxy trust; block direct-origin. |
| **Same cert across all services** | Cannot separate principals; key leak hits widely | Per-workload and per-environment identities/keys. |
| **Dev/prod share broad trust policy** | Test credentials enter production | Separate or constrain trust domains/caller policies. |
| **Key baked into container image** | One image leak allows lasting impersonation | Provision credentials at runtime, restrict rights, rotate, secret hygiene. |
| **Rotation via manual restarts** | Expired certs cause outages and error-prone rollouts | Automated rotation/reloads and expiry monitoring. |
| **No CA incident plan** | Compromised CA mints mass forged certs | CA hardening, trust-bundle rotation, isolate/revoke strategy. |
| **Ignoring live sessions on revoke** | Open TLS connections keep running | Connection lifetime/reconnect policies and actual revocation. |
| **Using mTLS instead of message security** | Brokers store payloads; queue replay leaves TLS protection | Topic ACLs, data minimization, job authority/idempotency. |
| **KMS Sign over mTLS is enough** | Privileged callee signs for unauthorized callers | Narrow APIs, approved jobs, and key-level IAM. |
| **Only unit-testing configs** | Real routes can bypass mesh/proxies | Hop-by-hop network/integration/failure tests and side-effect checks. |

**Common thread:** security decisions must rest on **verified identities, scoped privileges, and real boundaries**, not technology buzzwords or "internal" labels.

## 23. Step-by-step mTLS design and implementation workflow

### Step 1. Identify assets, callers, and impact points

List APIs, databases, brokers, KMS, admin/CI/CD, and sensitive data. For each connection, note caller/workload, callee, transmitted data, and consequences if peers are spoofed or content observed/tampered.

### Step 2. Draw a DFD with real TLS terminations

Mark client processes, sidecars, gateways, egress proxies, brokers, DBs, and external services. Every path must show **TLS start/end points**, not just a generic "HTTPS" arrow.

### Step 3. Write verifiable security objectives

For example: "Enrollment accepts only `grade-api-prod` identity for granted operations"; "clients lacking certs cannot reach internal APIs"; "tenant A users cannot read B despite valid mTLS"; "no plaintext fallbacks."

### Step 4. Choose identities and trust domains

Define DNS SANs or URI SANs/SPIFFE, trust anchors, issuing authorities, workload → certificate mappings, and environment isolation. Never use IPs/private subnets as sole identity.

### Step 5. Design certificate lifecycle and key protection

Attested issuance, suitable lifetimes, automated rotation, private-key permissions, trust-bundle rollouts, and runbooks for suspected leaks/CA compromise.

### Step 6. Configure bidirectional verification

Clients check chains and expected server identities; servers require/verify client certificates and resolve verified peer identities. Disable skip-verification paths and out-of-baseline TLS modes.

### Step 7. Place service authorization and business authorization

Permit only the right caller identities to invoke needed operations; still verify user/job, tenant, resource, approval, state, and callee execution privileges. mTLS never replaces PEP/PDP or DB/KMS grants.

### Step 8. Block bypasses across ingress, internal, and proxies

Check sidecar injection, direct ports, health/admin routes, plaintext listeners, service discovery, egress gateways, cert-forwarding headers, and trust flaws on local hops.

### Step 9. Design failures, retries, and availability

Define handshake failures, expired certs, CA outages, trust rotations, policy outages, connection pools, rate limits, and when services must pause. Never turn failures into plaintext/ALLOW.

### Step 10. Run negative and live-datapath tests

Test unknown CAs, expired/wrong identities, spoofed headers, bypasses, cross-tenant access, unprivileged workloads, rotation, revocation, duplicate events, and KMS/DB side effects. Test during deploy/canary/rollback too.

### Step 11. Observe and audit with control

Measure protected-hop coverage, handshake errors, cert expiry, policy denials, plaintext traffic, trust-bundle changes, and latency. Log identities/correlations safely without recording keys/secrets.

### Step 12. Review periodically as architecture evolves

When adding workers, namespaces, CAs, proxies, third-party partners, or DB connections, update the DFD, policies, cert issuance, and tests. A new service with a client cert **does not automatically inherit access to existing services**.

## 24. Practical exercise: mTLS for a certificate issuance platform

A learning platform deploys:

- `Student Portal` accesses `API Gateway` over HTTPS.
- `Course API` and `Completion Service` communicate internally.
- `Certificate Issuer` holds privileges to use a KMS certificate-signing key.
- `Notification Worker` only needs to send notifications.
- `Certificate DB`, broker, service mesh, and CA/workload identity controller.

Current architecture:

1. Certificate Issuer accepts any client cert from the cluster root CA; no service identity filtering.
2. `Notification Worker` and `Certificate Issuer` share one cert/identity.
3. A direct-origin path accepts plaintext HTTP to `/internal/issue`.
4. Gateway injects `X-User-Role`, yet the backend also accepts that header from direct callers.
5. `/internal/issue` signs any `payload` with any caller-supplied `key_id`.
6. Course API's client sets TLS `verify=false` upon encountering a SAN mismatch.
7. Certificates have long lifetimes with no expiry monitoring or rotation.
8. Dev workloads hold certs from the same CA and production policy accepts them indiscriminately.
9. When the CA expires/fails, operators enable permissive mode permanently.
10. TLS error logs dump entire private key files; queue replay lets old jobs re-sign.

### 24.1. Requirements

1. Draw a DFD with **at least four trust boundaries** and mark actual TLS/mTLS hops, including proxy termination.
2. Identify **at least eight flaws**, distinguishing transport, identity issuance, authorization, callee privilege, secret lifecycle, and replay flaws.
3. Write three security objectives: peer identity, certificate issuance authority, and fail-secure behavior.
4. Propose SANs/identities for three workloads, trust roots, and service authorization rules; describe dev/prod isolation.
5. Design **public issuance request → approved job → Issuer → KMS** without handing raw signing capabilities to other services.
6. Provide a cert issuance, rotation, cert/CA compromise response plan, and handling for active connections.
7. Write four negative tests, two failure/lifecycle tests, one replay test, and one positive test; verify KMS Sign/DB/events/outputs.
8. Choose four mTLS assurance metrics and two operational metrics.

### 24.2. Suggested solution

| Flaw | Analysis | Fix |
| --- | --- | --- |
| Accept any client cert | Valid chain does not equal permitted identity | Strict mTLS + per-service identity/action allowlist. |
| Shared Issuer/Notification identity | Signing privilege leaks to unneeded worker | Separate credentials and KMS grants; Notification does not sign. |
| Direct HTTP to Issuer | Bypasses mesh TLS and identity context | Block listener/route or equivalent enforcement. |
| Trust self-asserted `X-User-Role` | Proxy context spoofable | Backend trusts verified identity only from controlled sources/paths. |
| Arbitrary `key_id/payload` | Issuer acts as a signing oracle | Narrow API accepts approved jobs; server selects key/payload. |
| `verify=false` | Client fails to authenticate server | Issue cert with right SAN and enable verification. |
| Long cert life, no rotation | Leaked key lasts long; expiry causes outages | Shorter-lived credentials if operable + automated rotation. |
| Shared dev/prod CA/trust | Dev workloads overly trusted in prod | Split trust/identity policies by environment and operation. |
| Permissive forever | Plaintext bypasses mTLS objective | Time-bound migration, strict + telemetry. |
| Logged keys, job replay | Secret leakage and duplicate signing | Never log private keys; protect retries/job authority/idempotency. |

**Example identities:** `spiffe://learning.example/ns/prod/sa/course-api`, `spiffe://learning.example/ns/prod/sa/certificate-issuer`, `spiffe://learning.example/ns/prod/sa/notification-worker`. These must be **provisioned via workload attestation** and verified on the TLS context, not passed as header strings.

**Minimum test suite:** client without cert; cert from unknown CA; valid client cert for Notification calling Issuer; tenant A user requesting B's certificate; rotation near expiry; CA/IdP failure with no fallback; queue replaying old job; one valid job signed with the right key once per semantics. Check **KMS Sign events, job/DB state, output, audit, and actual network paths**, not just HTTP responses.

**Metrics:** percentage of protected hops using live mTLS, number of plaintext bypass paths, peer-policy denials, expiry/rotation health; plus p95 handshake latency and cert issuance failure rate. Define measurement scope carefully so admin ports and non-mesh hops aren't omitted.

## 25. Review checklist: "Mutual TLS in Service Communication"

- [ ] Have assets, threat model, and all protected hops across public/internal/service-to-service/DB/broker/partner flows been identified?
- [ ] Does the DFD clearly show TLS endpoints, gateway/sidecar termination, origination, and local hops?
- [ ] Are there explicit mTLS goals per hop rather than assuming "cluster mTLS" covers all paths?
- [ ] Do clients verify server cert chains and exact expected DNS/URI SAN identities?
- [ ] Do servers strictly require and verify client certs on mTLS endpoints rather than using optional certs that grant anonymous high privileges?
- [ ] Are cert purpose/EKU, validity, trust chain, and trust domain checked per policy?
- [ ] Does identity issuance/attestation issue certs only to the right workload, namespace/env, and task?
- [ ] Are certificates/private keys separated across differently privileged workloads, with dev/prod trust policies isolated?
- [ ] Do CAs/trust bundles have owners, audits, protected signing keys, rollover plans, and compromise procedures?
- [ ] Are private keys absent from source, container images, build logs, error traces, and overly permissive mounts?
- [ ] Are cert lifetimes, rotation/reload, connection reuse, expiry, and revocation semantics defined and tested?
- [ ] Do leaf/key compromise and CA/root compromise policies cover active connections, trust-bundle updates, and incident response?
- [ ] Does app peer identity come from TLS context/proxy trust rather than self-asserted `X-Verified-*` headers?
- [ ] Have direct-origin, plaintext ports, health/admin routes, and mesh-bypass paths been inspected?
- [ ] Do any permissive/plaintext hops have documented rationale, deadlines, owners, and zero impact on protected endpoints?
- [ ] Is workload identity treated strictly as authentication, with service actions/resources/tenants/approvals still requiring authorization?
- [ ] Are KMS/DB/broker IAM/grants scoped per service task so callers cannot hijack callee technical privileges?
- [ ] Are user identity/delegation and workload identity separated on connections multiplexing many user requests?
- [ ] Is TLS not mistaken for protection against SQL injection, BOLA, malicious payloads, or at-rest data leaks?
- [ ] Do queues/replays/DLQs/outboxes enforce separate permissions/retention and job authority, recognizing broker mTLS does not authorize messages?
- [ ] Have TLS baselines, protocol/crypto settings, and 0-RTT/replay risks been evaluated on the live stack?
- [ ] Do unknown CAs, wrong SAN/EKU, expired certs, missing certs, and policy timeouts never fall back to `verify=false`/plaintext/ALLOW?
- [ ] Are there positive/negative/failure/rotation/revocation tests inspecting side effects on DB/KMS/queues/outputs?
- [ ] Does runtime telemetry confirm live mTLS on sensitive hops rather than relying solely on declarative IaC/service mesh configs?
- [ ] Do audits/correlations record required identity, action, and outcome without private keys/tokens/excess PII?
- [ ] Have latency, renewal availability, trust drift, and shared CA/control-plane risks been measured with trade-offs and owners recorded?
- [ ] When adding services, namespaces, CAs, or egress partners, are identity/permission policies and regression tests re-reviewed?

**Conclusion:** **Mutual TLS in service communication** is an essential mechanism for protecting channels and authenticating **both ends of a connection**. Its value depends on accurate certificate identities, trustworthy PKI, private-key lifecycles, bidirectional peer verification, and enforcement across **every hop that truly needs protection**. mTLS never performs business authorization automatically; applications must still check caller/action/resource, restrict callee DB/KMS privileges, prevent bypasses, and fail securely. A trustworthy architecture does not just "turn on mTLS"—it **proves who connects to whom, under which identity, with what permissions, and what happens when certificates or policies fail**.
