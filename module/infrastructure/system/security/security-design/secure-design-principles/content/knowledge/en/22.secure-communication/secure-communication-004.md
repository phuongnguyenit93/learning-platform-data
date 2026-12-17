# Certificates and Trust Anchors

## Learning objectives

After this lesson, you can:

1. Explain **certificates**, **public/private keys**, **certificate authorities (CAs)**, **certificate chains**, **trust anchors**, and their roles in **secure communication**.
2. Distinguish **transit encryption**, **peer identity authentication**, and **resource access authorization**; avoid treating TLS/mTLS as an implicit admin privilege.
3. Describe how clients check **X.509 chains**, signatures, hostnames/SANs, validity periods, key usage, CA constraints, and trust policies before sending sensitive data.
4. Identify trust boundaries when TLS terminates at a load balancer, gateway, service mesh, or sidecar before continuing to the backend.
5. Design trust stores/anchors for public APIs and private workloads, narrowing trusted CAs/keys; never let an untrusted endpoint supply its own root.
6. Operate issuance, private key storage, renewal, CA rotation, certificate revocation, and recovery from lost or compromised trust anchors in a **fail-secure** manner.
7. Test invalid certificates, chains, SANs, environments, service permissions, reverse proxies, and revocation errors using Python, illustrative configurations, and a security scenario matrix.

## 1. Why learn certificates and trust anchors?

A payment API exchanges data over HTTPS. An attacker may control a Wi-Fi network, a proxy, or an intermediary machine on the path. If the client simply **encrypts to whichever server sends a certificate**, the attacker can spin up their own server, receive login credentials, and respond like the real service.

A connection is secure only when the client can answer **simultaneously**:

- **Who am I talking to?** Does the endpoint have an identity checked against the exact expected name/identity?
- **Why do I trust that?** Can the certificate be verified along a chain terminating at a **pre-installed and protected trust anchor**?
- **How far does this channel protect data?** Where does TLS terminate? From the termination point to the backend, are separate channel protections and authentication used?
- **Is the peer allowed to perform this operation?** A valid TLS connection still requires business authentication/authorization.
- **What if verification fails?** Does the client reject, or silently set `verify=False` to keep the connection going?

**Certificates and trust anchors** form the core enabling secure connections to establish identity at the right boundaries.

> **Design invariant:** Never send credentials, secrets, or sensitive data to a peer merely because the connection is encrypted. First verify the **exact target** identity based on a trust anchor provisioned from a trusted source, then enforce appropriate authorization.

This topic belongs to **Secure communication**: protecting communication must combine **least privilege**, **secure defaults**, **defense in depth**, **attack surface reduction**, **trust boundary identification**, and **fail-secure error handling**.

## 2. Concepts that must be distinguished

| Component | Purpose | Misconception to avoid |
|---|---|---|
| **Public key** | Public key used to verify signatures or in public-key cryptography | Merely having any public key tells you who owns it |
| **Private key** | Secret key used for signing or key agreement per algorithm | The private key must be sent to the client for verification |
| **X.509 certificate** | Binds a public key to an identity/name and metadata signed by an issuer | A self-signed certificate is inherently trustworthy |
| **Leaf/end-entity certificate** | Certificate for a specific server/client/workload | A leaf cert has authority to issue other certificates |
| **Intermediate CA** | CA issuing certificates within its granted scope | A validly signed intermediate can issue for any name/tenant |
| **Root CA** | CA at the apex of a PKI hierarchy | One root CA is always trusted by every client on the Internet |
| **Trust anchor** | Public key/certificate and metadata trusted by a verifier as the start of path validation | A root sent by the peer automatically becomes an anchor |
| **Trust store** | Collection of anchors and policies used by a verifier | Any PEM list is a trustworthy source |
| **Certificate chain** | Sequence leaf → issuer → issuer... terminating at an accepted anchor | Seeing any validly signed chain is sufficient |
| **TLS** | Protocol protecting connection confidentiality, integrity, and peer authentication per config | TLS also replaces action/resource authorization |
| **mTLS** | TLS where **both sides** present/verify identity via certificates when properly configured | Any valid client cert gets permission to call any API |
| **CSR** | Certificate signing request containing public key and proposed attributes | Self-asserting a SAN in a CSR makes that name authoritative |
| **SAN** | Subject Alternative Name: DNS/IP/URI... identities bound to the certificate | The `Common Name` field is always enough to verify hostname |
| **EKU/Key Usage** | Constrains allowed purposes for the key/certificate | A `clientAuth` cert always works for `serverAuth` |
| **Revocation** | Information invalidating a certificate before expiration | Expiration is the only revocation mechanism needed |

### 2.1. A trust anchor is not a secret

In PKI, a trust anchor typically consists of a **public key or public certificate** along with trust policy. What must be kept secret is the **CA private key** and the privilege to issue or modify anchors. A public key need not be confidential, yet **the list of trusted public keys** must be protected against unauthorized additions or edits.

A root certificate may be self-signed, but self-signing does not create trust. Clients trust a root because it was **placed into the trust store through a prior trustworthy process**.

### 2.2. Encryption, authentication, and authorization are three layers

**Encryption** protects data from eavesdropping on a transit segment. **Authentication** establishes the peer or principal, such as a service name in a certificate. **Authorization** decides which actions that principal may perform on which objects.

For example, `report-worker` completes mTLS with `invoice-data-api` and is verified with the right identity. That **does not** grant permission to read tenant B's invoices. The Data API must still check current grants/job scope, action, and resource.

## 3. Trust bootstrap: where do trust anchors come from?

Suppose a client downloads a certificate chain from `api.example.test`. If the client blindly accepts a `root.pem` supplied by **that very server** as a trust anchor, an attacker can:

1. Stand up a spoofed server.
2. Generate a rogue CA and leaf certificate and self-sign them.
3. Send both the leaf and the rogue root.
4. Be trusted by the client because the client just accepted a peer-chosen root.

**Bootstrap rule:** trust anchors must come from a source **already trusted beforehand or verified independently of the current connection**.

```mermaid
flowchart LR
    TS["Trust store provisioned by OS/app over trusted channel"] --> V["TLS verifier"]
    PEER["Peer on untrusted network"] -->|"Certificate chain"| V
    V --> C{"Chain + target name + usage + policy valid?"}
    C -- "No" --> D["Reject connection"]
    C -- "Yes" --> E["Verified peer identity"]
    E --> A["Authorization by action and resource"]
    A -->|"PERMIT"| X["Process data within scope"]
    A -->|"DENY/UNKNOWN"| D
```

### 3.1. Three practical trust store patterns

**OS/browser public CA store.** Fits public HTTPS per platform policy. Clients must protect trust store modification rights, keep OS updates current, and enforce hostname verification.

**Application-specific private CA store.** Fits internal services, devices, or partners with bounded trust domains. Add only organization-approved CAs/anchors; never auto-fetch roots from the endpoint being verified.

**Workload identity trust bundle.** A service mesh or workload identity system can distribute verified bundles. It still requires secure bootstrap, control-plane identity, issuance conditions, rotation management, and permissions over trust bundle updates.

A system can combine multiple stores (e.g., public APIs use the OS store, control-plane mTLS uses an internal CA). Avoid using **one overly broad trust bundle for all purposes** just for convenience.

### 3.2. Public key pinning and trust anchors

**Pinning** restricts accepted peers to a specific key or key set rather than trusting every valid chain from general CAs. It can mitigate certain mis-issuance risks, yet introduces **outage risk when keys change**.

If pinning is used, ensure:

- Explicit scope: which endpoint's public key/cert is pinned.
- **Backup pins and tested rotation procedures**.
- Never accept new pins from an unverified peer response.
- Recovery paths if a private key leaks or devices stay offline long-term.
- Evaluation of real benefit versus operational cost and existing PKI controls.

Pinning should not be considered the default for every web app; regular certificate and key updates are normal operational hygiene.

## 4. X.509 certificate structure and critical fields

A certificate is not just a "`.crt` file." It contains a public key and metadata signed by an issuer in a standardized format. For TLS, the verifier must evaluate the **meaning** of fields, not just verify signatures.

| Field / extension | Security meaning | Common mistake |
|---|---|---|
| `Subject` | Information about the issued subject | Trusting any Common Name string as the server name |
| `Subject Alternative Name (SAN)` | DNS/IP/URI... identities bound to the certificate | Not matching against expected hostname/identity |
| `Issuer` | Declared issuer name | Trusting an issuer merely for a display name like "Company Root CA" |
| `Validity` | `notBefore`, `notAfter` | Accepting expired certs or ignoring skewed clocks |
| `Subject Public Key Info` | Algorithm and public key | Lacking policy on key type/strength |
| `Signature Algorithm / Signature` | Mechanism used by issuer to sign cert content | Allowing algorithms outside policy |
| `Basic Constraints` | Distinguishes CA from end-entity; limits path length | Letting a leaf act as a CA or ignoring CA limits |
| `Key Usage` | Permits specific key usages | Using keys for unauthorized purposes |
| `Extended Key Usage` | Purposes like `serverAuth`, `clientAuth` | Using a `clientAuth` cert as a server cert unchecked |
| `Name Constraints` | Limits names a subordinate CA may issue | Allowing an intermediate to issue outside approved domains |
| `Authority Key Identifier` / `Subject Key Identifier` | Aids locating and identifying related keys | Treating key identifiers as trust proof by themselves |
| `Serial Number` | Cert identifier per issuer for management/revocation | Treating serial numbers as secrets or anti-spoofing proof |
| `CRL Distribution Points` / AIA | Info supporting revocation/issuer retrieval per model | Assuming having OCSP/CRL URLs means revocation was checked |

### 4.1. SAN matters more than Common Name

For modern HTTPS validation, **DNS/IP names must be matched against SAN** per library/platform policy. Do not rely on Common Name as a general fallback. If a client connects to `billing.internal.example`, a cert issued only for `orders.internal.example` **is invalid for Billing**, even if signed by the same CA.

**The verified hostname must come from the endpoint the client intends to call**, not from a hostname injected by an attacker into a certificate or header.

A SAN can hold multiple names; organizational policy should limit issued names and avoid wildcards or overly broad shared certs across domains of differing trust levels.

### 4.2. DNS, IP, and URI identities differ

- **DNS SAN:** hostnames such as `api.example.test`, typical for HTTPS.
- **IP SAN:** IP addresses when connecting and verifying directly by IP per platform rules; a DNS SAN is not automatically valid for an IP address.
- **URI SAN:** usable in workload identities, such as `spiffe://prod.example.test/ns/payments/sa/billing`, requiring a verifier that understands the structure and trust domain.

Never automatically turn `spiffe://...` into `admin` privilege. Identity is a **verified attribute**; authorization must check permissions for the action and resource.

### 4.3. Root/intermediate roles differ from leaf roles

Example:

```text
[Anchor] Organization Root CA
    |
    +-- Intermediate CA: service-prod
           |
           +-- Leaf: SAN DNS=payments.internal.example
```

The verifier must build a **valid certification path** from the leaf through intermediates to a trusted anchor. At each step it must validate CA capability, signatures, key usage, constraints, and relevant policies. A leaf signed directly by an arbitrary private key creates no trust if its issuer cannot chain back to an approved anchor.

Some root certs carry distinct validity fields or extensions; how trust anchors are represented and validated may differ from intermediate certificates. **Never write simplified custom chain validation logic** to replace a maintained TLS/X.509 implementation.

## 5. What does a TLS handshake achieve?

Modern TLS provides a channel protecting confidentiality and resisting tampering, with server authentication per configuration. Conceptually, in TLS 1.3:

1. The client initiates a connection to the expected server name, proposing TLS capabilities and key shares.
2. Both sides select handshake parameters and derive session secrets via key agreement.
3. The server sends its certificate chain and **proves possession of the matching private key** via protocol-protected handshake messages.
4. The client verifies the chain to a **trust anchor**, hostname/SAN identity, validity, and policy.
5. Both sides complete handshake integrity verification and exchange application data over the protected channel.
6. With **mTLS**, the client also presents its certificate and proves private key possession if required and configured by the server.
7. The application enforces authorization by user/service, action, tenant, and object; TLS does not replace this step.

This is a **conceptual description**, not a byte-level transcript of every TLS flow or a complete specification of all protocol options.

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as TLS server
    participant T as Local trust store
    participant A as Application authorization
    C->>S: ClientHello + SNI/options
    S-->>C: Handshake, certificate chain, proof
    C->>T: Verify chain to trusted anchor
    T-->>C: Chain/policy verification result
    C->>C: Match SAN/hostname and conditions
    alt Chain/target name valid
        C->>S: Finish TLS, send protected request
        S->>A: Principal + action + resource
        A-->>S: PERMIT or DENY
        S-->>C: Authorized response
    else Cert/hostname invalid
        C--xS: Abort handshake, send no secrets
    end
```

### 5.1. TLS 1.2 and TLS 1.3

TLS 1.3 is usually preferred when both sides support it; TLS 1.2 may remain permitted under suitable policy, algorithms, and configuration. Do not re-enable deprecated legacy protocols to work around legacy clients. Verify versions and cipher suites against organizational baselines and client/server compatibility.

Never choose settings that cause libraries to **accept invalid certificates** just to make a connection succeed. Diagnose certificate errors and fix the true cause: name, trust store, chain, clock, issuer, or policy.

### 5.2. TLS is bounded by its termination points

TLS protects data **on each TLS connection segment**. If HTTPS terminates at a gateway and the gateway sends plaintext HTTP to the backend, data is no longer protected by TLS on that later segment. Include that segment in the threat model.

A segment may acceptably be protected by other approved controls in specialized environments after analysis; however, **never treat "client uses HTTPS" as proof that the entire route is encrypted**.

### 5.3. TLS 1.3 0-RTT and replay

When **early data/0-RTT** is enabled, application data can be sent early under certain protocol conditions, yet 0-RTT carries **replay risks**. Do not route money transfers, privilege changes, or actions with non-idempotent side effects over 0-RTT without designed replay protections and policies. TLS 1.3 does not solve all application-layer replay.

## 6. Logical client certificate verification checklist

An HTTPS client, via a trusted TLS stack and application policy, must semantically perform at least these steps:

| Step | Condition | On failure |
|---|---|---|
| 1. Determine target endpoint | URL/hostname chosen by trusted config/policy | Do not trust arbitrary endpoints from uncontrolled input |
| 2. Select trust store | Approved OS/application anchors | Do not import roots from unverified responses |
| 3. Build chain | Valid path from leaf through issuers to anchor | Reject incomplete or invalid chains |
| 4. Check signatures/algorithms | Signatures, key types/strengths per policy | Reject if non-compliant |
| 5. Check CA constraints | Basic constraints, key usage, name/path limits | Reject unauthorized issuers |
| 6. Check validity | `notBefore/notAfter`, trusted system time | Reject certs invalid under policy |
| 7. Check exact peer | DNS/IP SAN or defined identity URI | Reject name mismatch |
| 8. Check purpose | `serverAuth`/`clientAuth` and app policy | Reject wrong-purpose certs |
| 9. Check revocation | Per trust domain's revocation/lifetime mechanism | Handle per risk policy, never fail open arbitrarily |
| 10. Enforce authorization | Current principal/actor/action/resource/tenant | DENY/UNKNOWN produces no side effects |

**Never conclude a valid chain "is allowed to connect anywhere."** A trusted CA can issue a valid cert for `example-a.test`, while the client intends to reach `example-b.test`. Hostname validation is what prevents identity confusion here.

### 6.1. SNI and hostname validation are not the same

**SNI** tells the server which hostname the client wants to reach so it can pick the right certificate. The client **sending SNI** does not replace checking the server's certificate. If the server returns a different certificate, the client must still compare SAN/hostname.

### 6.2. Redirects and proxies are additional boundaries

An HTTP client following redirects automatically can be sent to a different hostname. Credentials must not automatically travel to a new domain outside policy; valid TLS at the new domain proves only **the new domain**, not that it is allowed to receive tokens meant for the old domain. Check redirect allowlists, header forwarding, and SSRF exposure.

An environment proxy (`HTTP_PROXY`, `HTTPS_PROXY`) or modified trust store can alter where traffic flows. Control runtime configurations and installed certificate authorities, especially on services holding sensitive credentials.

## 7. mTLS: protecting service-to-service communication

**Mutual TLS** lets the server verify the client workload's identity while the client verifies the server. It is valuable at service mesh boundaries, control/data planes, microservices, CI/CD agents, and high-assurance partner APIs.

```mermaid
flowchart LR
    W["Report worker, workload identity W"] -->|"mTLS client cert"| D["Report-data API"]
    CA["Workload CA / trust bundle"] -. "Issue and verify identities" .-> W
    CA -. "Issue and verify identities" .-> D
    D --> P{"Identity + action + tenant/resource?"}
    P -- "PERMIT" --> S[("Scoped report data")]
    P -- "DENY/UNKNOWN" --> X["Return no data"]
```

### 7.1. What mTLS proves and does not prove

When properly verified, mTLS proves the peer possesses the private key bound to a certificate issued by a valid trust chain carrying the expected identity. It **does not prove**:

- The client may read every object in the data service.
- The original actor approved a transaction.
- The service holds Admin privileges because it sits in the `platform` namespace.
- The workload was not compromised after receiving its certificate.
- The cert was not issued via a misconfigured identity process.
- Messages inside the request carry a genuine tenant ID.

Separate **workload authentication** from **action/resource authorization**.

### 7.2. Verifying client certs at an API server

An API receiving client certificates must not let every cert under the same root CA execute every action. Policies must bind:

- Permitted trust domain or issuer.
- Exact identity from SAN URI/DNS per system rules.
- Service/workload name, namespace, environment.
- Operations such as `report:read`, `payment:initiate`, `config:publish`.
- Tenant/job/resource and delegation lifetime.
- Additional policies or verified user context for sensitive operations.

### 7.3. Distinct certificates per workload

If `report-worker` and `billing-api` share one client certificate/private key to simplify deployment, compromising one allows impersonating the other. Designs should provision separate identities, separate rotation, separate key storage, and issuance policies preventing low-privilege workloads from obtaining high-privilege workload certificates.

### 7.4. Shared CAs across multiple trust domains

Sharing one root CA across staging, production, admin, and user-facing services increases blast radius if an issuer or trust store is misconfigured. Separate CAs/intermediates/trust domains by environment and function, defining federation explicitly when cross-communication is needed. **CA count is not a standalone KPI**; what matters is scoped delegated authority and enforceable access control.

## 8. TLS termination boundaries and internal hops

Suppose a client accesses a SaaS via CDN, ingress, and backend:

```mermaid
flowchart LR
    C["Browser / mobile"] -->|"TLS #1: public HTTPS"| E["CDN / ingress TLS terminator"]
    E -->|"TLS #2: internal mTLS or HTTPS"| G["API gateway"]
    G -->|"TLS #3: mTLS"| B["Billing API"]
    B -->|"TLS #4 + DB auth"| D[("Database")]
    ID["Identity control plane"] -. "Issues scoped identities" .-> G
    ID -. "Issues scoped identities" .-> B
```

At every TLS termination point:

1. **Who sees plaintext?** A terminating gateway can access request data; evaluate IAM, audit, retention, plugins, and logs.
2. **Who initiates the next TLS hop?** The gateway must verify the backend's SAN and trust anchor, not just enable outbound encryption.
3. **Which identities are forwarded?** `X-User`, `X-Forwarded-*`, or client cert headers can be spoofed if the backend accepts input from arbitrary sources.
4. **Can the backend be called directly?** If so, ingress-only checks can be bypassed.
5. **Is there object-level authz?** A gateway verifying TLS does not prove permission to read a specific invoice.
6. **Are admin/health/metrics paths unusual?** Avoid accidentally exposing plaintext listeners or unauthenticated admin endpoints.
7. **What is the fallback when certificates fail?** Never downgrade to HTTP to "keep running."

### 8.1. TLS passthrough vs. TLS re-encryption

- **Passthrough:** the middle layer does not terminate application TLS, yet must check routing, SNI, ACLs, and target endpoints; never claim application-level authorization if it cannot inspect plaintext.
- **Termination + re-encryption:** each hop establishes a separate TLS channel, each verifying peers and managing separate credentials.
- **Termination + plaintext backend:** considered only under an approved threat model and compensating controls; never call it "end-to-end TLS" if content travels in plaintext.

### 8.2. A service mesh does not replace application policy

A service mesh can automate cert issuance, mTLS, rotation, and network identity enforcement. Yet **sidecar bypasses**, routes to backends outside the mesh, mis-provisioned service accounts, or overly broad policies still cause risk. Backends must enforce data permissions by design; mesh policies must be tested with real identities on every entrypoint.

## 9. Designing internal PKI for secure communication

An internal system may use a tightly protected root CA, intermediates for routine issuance, and short-lived leaf certificates for workloads.

```text
Trust root: prod workload trust domain
        |
        +-- Issuing CA: payments-prod
        |       +-- Leaf: billing-api
        |       +-- Leaf: payments-gateway
        |
        +-- Issuing CA: reporting-prod
                +-- Leaf: report-worker
                +-- Leaf: report-data-api
```

**Not every team needs its own root.** Specific designs depend on trust scope, administrative authority, policy mandates, offline recovery, and platform capabilities.

### 9.1. Separating issuance privilege from usage privilege

The **issuer's** privilege differs from the **workload's** privilege. If a worker processing untrusted files can mint certificates for `admin-api`, it can turn a local compromise into administrative service impersonation.

Constraints:

- Who can submit CSRs, and for which identities?
- Who attests the CSR subject (service account, node, namespace, attestation)?
- Who may approve and sign which SANs/EKUs?
- Can a workload self-assert another service's SAN?
- Where are leaf private keys generated and stored?
- Can certificates be issued across environments or tenants?
- Which certs may act as CAs versus endpoint-only certs?
- How are issuance/revocation/rotation audited?

A CSR is a **request**, not an authorization decision. Issuers must never sign arbitrary SANs written by the caller.

### 9.2. Private keys and secret exposure

For private keys:

- Provision only to workloads actually using the key, with appropriate file/volume permissions and identities.
- Keep private keys out of images, Git, tickets, logs, tracing, and email.
- Prefer workload identity mechanisms and short-lived keys where supported by the platform.
- For high-blast-radius CA/signing keys, consider HSM/KMS protection and split-approval workflows.
- Blocking key export does not stop misuse of signing APIs; restrict `Sign` permissions as well.
- On suspected key exposure, revoke/rotate per runbook and check copies in logs/backups.

### 9.3. Workload certificates cannot live forever

Short-lived certs bound how long an attacker can use a leaked private key, while raising demands on automation and reliability. Ensure:

- Renewal **before** expiration with adequate buffer.
- Safe cert/key updates minimizing downtime.
- Server/sidecar certificate **reloading** where supported by the platform.
- Handling clock skew and temporary CA/issuer unavailability.
- Monitoring expiry, TLS handshake failure rates, issuers, and trust store drift.
- Never self-renew by disabling verification or falling back to shared keys.

## 10. Python HTTPS client: keep verification enabled, do not rewrite TLS

**Intent-safe example** using Python's TLS stack. This is instructional code, not advice to run in production without environment-specific testing and configuration.

```python
import http.client
import ssl


def fetch_health(
    hostname: str,
    *,
    ca_bundle_path: str,
    client_cert_path: str | None = None,
    client_key_path: str | None = None,
) -> tuple[int, bytes]:
    # hostname and CA bundle must come from trusted config,
    # never arbitrarily from user query params.
    context = ssl.create_default_context(
        purpose=ssl.Purpose.SERVER_AUTH,
        cafile=ca_bundle_path,
    )
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True

    # Load client credentials only if the endpoint requires mTLS.
    if (client_cert_path is None) != (client_key_path is None):
        raise ValueError("Both client cert and key are required")
    if client_cert_path is not None:
        context.load_cert_chain(
            certfile=client_cert_path,
            keyfile=client_key_path,
        )

    connection = http.client.HTTPSConnection(
        host=hostname,
        port=443,
        context=context,
        timeout=5,
    )
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        return response.status, response.read(65536)
    finally:
        connection.close()


# Interface illustration, makes no live network calls:
# fetch_health(
#     "billing.internal.example",
#     ca_bundle_path="/etc/app/trust/billing-ca.pem",
#     client_cert_path="/etc/app/tls/client.crt",
#     client_key_path="/etc/app/tls/client.key",
# )
```

### 10.1. Why this example avoids `verify=False`

- `ssl.create_default_context()` uses sensible verification defaults provided by the TLS stack.
- `cafile` is a trust bundle **provisioned via a trusted channel**, not fetched from the response being verified.
- `check_hostname=True` matches the target name against the server's certificate.
- `CERT_REQUIRED` requires a valid certificate in the client's server-auth context.
- `minimum_version` sets the policy floor; production configs should consider TLS 1.3 where compatible and approved.
- With mTLS, `load_cert_chain` lets the client present its identity **to the requesting target**; never transmit private keys over HTTP.
- `hostname` comes from trusted configuration; taking it from arbitrary user input introduces SSRF/redirect risks and credential leaks to wrong services.
- The TLS client still requires **HTTP-level authentication/authorization** and proper response/status validation.

**Limitations:** This code does not itself enforce an allowlist on `hostname`, handle retries/idempotency, enforce business policies, check revocation, verify custom URI identities, or implement certificate reloading. Those responsibilities belong to the concrete system design.

### 10.2. Anti-pattern: TLS enabled without peer verification

```python
# ANTI-PATTERN — DO NOT use for communication carrying credentials.
import ssl

bad_context = ssl._create_unverified_context()
# Or depending on library: verify=False, check_hostname=False.
```

A channel can be **encrypted to an attacker-controlled machine** if certificate checking is skipped. "Only on the internal network" or "just for debugging" does not make this fallback safe in production.

### 10.3. When a device uses a self-signed cert

Right direction: install the **corresponding trust anchor or public key** via a protected bootstrap process and verify the exact identity. Never use `CERT_NONE` to "accept self-signed," because the client will then accept forged certificates from attackers as well.

## 11. Python mTLS server: a valid certificate must still match the right workload

Example TLS server context requiring client certificates:

```python
import ssl


def make_mtls_server_context(
    server_cert: str,
    server_key: str,
    client_ca_bundle: str,
) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(
        certfile=server_cert, keyfile=server_key
    )
    context.load_verify_locations(cafile=client_ca_bundle)
    context.verify_mode = ssl.CERT_REQUIRED
    return context
```

The server must also **bind that context to the TLS listener** and verify client identity after handshake completion before processing sensitive requests. Merely instantiating an `SSLContext` does not prove every listener enforces mTLS.

### 11.1. Checking identity from a TLS-verified SAN

This example assumes workload certs carry an **authoritatively issued URI SAN**. The function below provides **additional authorization after the TLS stack has verified the chain, usage, and certificate**:

```python
def authorize_verified_workload(
    verified_peer_cert: dict,
    *,
    allowed_uris: frozenset[str],
) -> str:
    # verified_peer_cert must come from an authenticated TLS session,
    # NEVER deserialized from client-sent JSON/headers.
    entries = verified_peer_cert.get("subjectAltName", ())
    uris = [
        value
        for san_type, value in entries
        if san_type == "URI"
    ]
    if len(uris) != 1:
        raise PermissionError("Missing or ambiguous workload identity")
    identity = uris[0]
    if identity not in allowed_uris:
        raise PermissionError("Workload is not authorized")
    return identity
```

**Why verify the exact URI SAN?** A `report-worker` workload must not impersonate `admin-api` just because the same CA issued both. Production models must also define **trust domains**, issuers, SAN rules, and workload–certificate bindings. Some deployments use non-URI identities or standardized SPIFFE frameworks; apply matching policies rather than blindly copying this helper.

**Important:** `verified_peer_cert` comes from the **TLS-stack-verified handshake result**. If callers can pass a dict containing an `admin` URI directly, this function is not authentication. Never replace chain verification with SAN string checks.

### 11.2. Negative unit tests for identity policy, not cryptography

```python
def test_authorized_workload_identity():
    peer = {
        "subjectAltName": (
            ("URI", "spiffe://prod.example/ns/reporting/sa/report-worker"),
        )
    }
    allowed = frozenset({
        "spiffe://prod.example/ns/reporting/sa/report-worker",
    })
    assert authorize_verified_workload(
        peer, allowed_uris=allowed
    ) == "spiffe://prod.example/ns/reporting/sa/report-worker"


def test_wrong_workload_cannot_reuse_same_ca():
    peer = {
        "subjectAltName": (
            ("URI", "spiffe://prod.example/ns/admin/sa/admin-api"),
        )
    }
    allowed = frozenset({
        "spiffe://prod.example/ns/reporting/sa/report-worker",
    })
    try:
        authorize_verified_workload(peer, allowed_uris=allowed)
        assert False, "Unauthorized identity was accepted"
    except PermissionError:
        pass


def test_missing_or_multiple_uri_sans_are_rejected():
    allowed = frozenset({
        "spiffe://prod.example/ns/reporting/sa/report-worker",
    })
    for peer in (
        {"subjectAltName": ()},
        {
            "subjectAltName": (
                ("URI", "spiffe://prod.example/ns/reporting/sa/report-worker"),
                ("URI", "spiffe://prod.example/ns/admin/sa/admin-api"),
            )
        },
    ):
        try:
            authorize_verified_workload(peer, allowed_uris=allowed)
            assert False, "Ambiguous identity was accepted"
        except PermissionError:
            pass
```

These tests illustrate **verified-identity matching policy**. They do not prove live TLS verified trust anchors, SAN/EKU, expiration, or private key protection. Verifying those requires **integration tests with real server/client certificates in a controlled environment**.

### 11.3. Action authorization must remain separate

Even when `authorize_verified_workload` permits `report-worker` to connect to the Data API, the backend must still verify `action=report:read`, tenant, and report ID against an authoritative job/grant. An accurate URI SAN does not grant access to all data.

## 12. Hands-on certificate inspection with common tools

The following commands are **reference examples**, not executed outputs. Use only on endpoints or files you are authorized to inspect; substitute real hostnames/paths.

### 12.1. Inspecting certificate details from a file

```sh
openssl x509 -in server.crt -noout -text
```

When reading, focus on SAN, Subject/Issuer, validity, Basic Constraints, Key Usage/EKU, algorithms, and serial. **Reading a cert file does not tell you whether the private key is safe or whether the runtime endpoint actually serves this cert.**

### 12.2. Checking a chain against an expected trust store

```sh
openssl verify \
  -CAfile trusted-roots.pem \
  -untrusted intermediate-chain.pem \
  -purpose sslserver \
  -verify_hostname api.example.test \
  server.crt
```

`trusted-roots.pem` must contain **independently verified** roots/anchors, not an unreviewed root sent by the peer. Exact command/flag behavior can vary across OpenSSL versions and trust anchor handling. CLI chain checks do not replace testing TLS handshakes through the real application library.

### 12.3. Inspecting an HTTPS server over the network

```sh
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile trusted-roots.pem \
  -showcerts
```

`-servername` sends SNI; `-verify_hostname` enforces hostname matching. Interpret the **verification result code, TLS version, and chain**; `CONNECTED` alone does not prove a valid certificate.

This illustrative command checks **one endpoint** at one point in time. Behind ingress/CDN/LBs, check the exact host and port across each trust boundary.

### 12.4. For mTLS

When authorized and holding a dedicated **test** client certificate:

```sh
openssl s_client \
  -connect report-data.internal.example:443 \
  -servername report-data.internal.example \
  -verify_hostname report-data.internal.example \
  -verify_return_error \
  -CAfile trusted-server-roots.pem \
  -cert test-client.crt \
  -key test-client.key
```

Never place test or production private keys into terminal histories, logs, or out-of-scope artifacts. Handle any tool output that prints secrets appropriately. Never use an admin service key just to prove an endpoint supports mTLS.

## 13. Kubernetes and certificates: separating secret ops from issuance authority

Kubernetes can mount certificates/keys from Secrets or from a workload identity system. An HTTPS Ingress can reference a TLS Secret:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: billing-public
  namespace: billing
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - billing.example.test
      secretName: billing-server-tls
  rules:
    - host: billing.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: billing-api
                port:
                  number: 8080
```

**This is an illustrative configuration**; `ingressClassName`, TLS termination, Secret reloading, and upstream protection depend on the controller.

### 13.1. Mandatory questions after configuring Ingress TLS

- Which issuer created/renews `billing-server-tls`? Does the SAN match `billing.example.test`?
- Who can read/modify Secrets, create Pods mounting Secrets, or edit Ingresses?
- Does the ingress controller pick up new certificates on rotation?
- Is ingress to backend port 8080 **plaintext**? Is there mTLS/HTTPS on that hop?
- Can the backend API be called outside ingress? If so, how does backend authorization work?
- Can `X-Forwarded-*` and identity headers be spoofed by clients?
- Do NetworkPolicy, admission, IAM, and service accounts stop another Pod from stealing trust bundles/private keys?

### 13.2. Kubernetes Secrets and certificate managers

Kubernetes Secrets commonly store data encoded in **Base64**, which is not secret encryption. Secret access depends on RBAC, Pod create/mount rights, node/container isolation, and platform policies. Enabling encryption at rest where needed **does not replace** runtime access controls.

Automated cert-issuance/rotation controllers cut manual toil, yet must be privilege-restricted:

- Which namespaces/services may request certificates?
- Can one request SANs belonging to another workload?
- Which issuers apply to staging vs. production?
- Can anyone create a `ClusterIssuer` or edit CA trust stores?
- If the issuer fails, does the app disable TLS verification or continue within defined lifetimes?

**Issuance automation is a high-privilege control plane**; protect it from untrusted workload inputs.

## 14. Controlling issuers and trust anchors in multi-tenant SaaS

A multi-tenant SaaS may connect to many partner APIs over TLS. If a team adds a **partner-sent CA** to the system-wide trust store, every service sharing that store could trust that root, expanding the attack surface.

Instead of broad trust:

1. Identify which exact endpoints/partners require custom trust.
2. Verify the partner's CA/trust bundle through an authoritative channel **outside the connection being established**.
3. Scope the trust store to the specific client/adapter contacting that partner.
4. Keep hostname/SAN verification and redirect/allowlist policies enforced.
5. Never use partner certificates to authenticate internal admin APIs.
6. Manage partner CA rotation/expiry/compromise separately from internal service CAs.
7. Record acceptable trust-domain sharing levels in an ADR.

### 14.1. Per-tenant certificates

If each tenant has custom domains or partner mTLS, per-tenant certs/identities may be needed. This reduces key/identity sharing risks at the cost of issuance, renewal, SNI mapping, and revocation work. Never let tenant A request a certificate with tenant B's SAN merely by submitting a domain name in an API.

### 14.2. TLS assures the right domain, not trustworthy partner content

A connection to a partner endpoint with a valid certificate can still return malicious JSON or malformed data. Validate schemas, sizes, formats, business rules, and guard against SSRF/deserialization. **Secure communication does not replace input validation.**

## 15. Certificate lifecycle: from issuance to retirement

A certificate has a lifecycle aligned with identity and permission changes.

```mermaid
flowchart LR
    A["Verified identity/CSR"] --> B["Issuer approves SAN/EKU/scope"]
    B --> C["Issue time-bound leaf cert"]
    C --> D["Deploy and verify trust"]
    D --> E["Monitor handshakes + expiry"]
    E --> F{"Renew / rotate / revoke?"}
    F -- "Renew" --> B
    F -- "Revoke" --> R["Block usage per policy, revoke key/identity"]
    F -- "Continue" --> E
    R --> G["Audit, incident response, re-test"]
```

### 15.1. Issuance

The issuer must verify the caller has authority to claim the requested identity (DNS/SAN/URI). A CSR can hold arbitrary client-supplied names; **the issuer must validate those names** rather than signing blindly because the request arrived over TLS.

### 15.2. Deployment

Private keys must stay scoped to the server/workload using them. Unnecessarily copying one private key across multiple domains/apps means compromising one affects many endpoints. Consider key storage, filesystem permissions, secret injection, and HSM/KMS where suitable.

### 15.3. Renewal

Automate ahead of expiration with buffer for clock skew/CA outages, supporting key changes and tested reloads. Never merely replace a cert file on disk and assume the listener uses it; verify runtime certificates via handshakes.

### 15.4. Revocation

When a key leaks, a service retires, a tenant loses access, or an issuer is compromised, enforce revocation and re-issuance policies. **Certificate expiration is insufficient** if a compromised key still has a long lifetime remaining.

### 15.5. Checking lingering credentials

A client certificate revoked in the control plane may persist in Pod memory, session caches, or backups. Measure **the lag from revocation until every verifier rejects it** relative to your threat model.

## 16. Trust anchor rotation: how to swap roots without turning off TLS

**Replacing a leaf certificate** and **replacing a CA root/trust anchor** have different scopes.

- Replacing a leaf can keep the same CA/trust anchor; clients validate chains as before.
- Replacing an intermediate may require distributing chains/trust bundles and verifying path building.
- Replacing a root can break connectivity for **every client that has not updated its anchor**.
- If a root is compromised, continuing to trust it during a transition gives attackers a window to exploit it.

### 16.1. Planned rotation: controlled overlap

For moving from `Root-A` to `Root-B` when A is **not** compromised:

1. Approve the plan, backup/recovery, new issuer permissions, and trust domain scope.
2. Distribute `Root-B` to clients **via an authoritative trust-store update channel**.
3. Allow a bounded A/B overlap period, monitoring offline clients/agents.
4. Issue new leaf/intermediate certs under B per policy; verify handshakes and live identities.
5. Identify nodes still relying on A and handle offline updates.
6. Remove A from trust stores/issuers on schedule, revoke signing rights, alert on legacy versions.
7. Test **controlled** rollback without adding arbitrary roots or downgrading verification.

Not every client or device supports two anchors simultaneously; rollouts must account for deployment constraints.

### 16.2. Compromised root: overlap can be dangerous

If A's private key leaked, trusting "both A and B" lets attackers keep minting valid certs under A. You need an **independent recovery path or pre-provisioned backup root**, managing trust lists, bundle versions, and revocation timing. Never install B merely because a bundle was **self-signed by B** over an untrusted channel.

### 16.3. Long-offline nodes

Devices missing the A→B update may permanently lose connectivity once A is removed. Rotation design must define offline upgrade modes, legacy agent support windows, and authenticated recovery—never an unconditional "bootstrap-any-CA" endpoint.

### 16.4. Anti-rollback state

If trust bundles are versioned and signed, enforce replay/rollback protection. An older once-valid bundle containing Root-A could be replayed by an attacker to restore trust in a retired CA.

**Revisions/epochs must be protected** and persist across restarts/failovers as supported by the platform. Safe rollback issues a **new bundle with a higher revision** containing approved content rather than arbitrarily decrementing revision numbers.

## 17. Revocation, offline state, and short-lived certificates

Common revocation mechanisms include **CRLs**, **OCSP**, OCSP stapling, or internal identity systems using very short-lived, frequently re-issued certificates. Each differs in freshness, availability, and enforcement.

| Mechanism | Benefit | Limitations to evaluate |
|---|---|---|
| Short-lived expiration | Shrinks key exposure window if renewal stops | No instant revocation while still valid |
| CRL | Issuer-published list of revoked certs | Issuance/download lag, caching, scale, offline handling |
| OCSP | Queries cert status via appropriate mechanism | Fail-open/fail-closed policy, latency, privacy, availability |
| OCSP stapling | Server supplies status response to client | Uneven client/server support and freshness |
| Workload identity rotation + policy | Rapid internal identity/cert turnover | Depends on control plane, issuer, bundle propagation |
| Trust anchor removal | Removes an entire issuer domain from trust | Large blast radius; offline clients, rollback, recovery |

**No single mechanism fits all clients and CAs.** Define a **revocation SLA** matched to risk. High-privilege internal services may require short-lived certs plus online issuer/policy/authorization checks on sensitive operations rather than waiting for expiration.

### 17.1. What is Certificate Transparency in this context?

For public HTTPS, **Certificate Transparency (CT)** aids detecting/monitoring certificate issuance in supported ecosystems. CT **does not replace** chain validation, hostname verification, or object-level authorization. Internal PKIs do not by default use public CT in the same manner.

### 17.2. When revocation services fail

Avoid blanket rules like "allow on every OCSP timeout" or "halt every service completely." Policy depends on assurance level, protocol, client capabilities, cert lifetime, and operation sensitivity. **Never let applications drop all verification** when revocation status is unreachable.

## 18. Certificate and trust anchor anti-patterns

| Anti-pattern | Why it is dangerous | Fix |
|---|---|---|
| `verify=False` in HTTP clients | No peer authentication; MITM can steal secrets | Use TLS verification with proper CA/trust |
| `check_hostname=False` | Cert for another hostname may be accepted | Verify SAN against target endpoint |
| Downloading `root.pem` from peer to trust | Lets untrusted source grant itself trust | Bootstrap anchors independently with approval |
| Trusting any self-signed cert | "Self-signed" proves no owner | Trust only securely distributed anchors |
| ClientCert signed by CA → admin | Confuses authentication with authorization | Bind identity + action/resource |
| Using staging cert in production | Opens wrong-environment trust domain | Separate CAs/issuers/policies and run cross-env tests |
| Overly broad wildcard SAN certs | Compromising one key affects many hostnames | Reduce key sharing; issue per service/domain |
| Unrestricted issuer permissions | Workload requests `admin` SAN | CSR validation and issuer policy |
| Placing root CA private key on every Pod | Compromising a Pod can forge domain-wide certs | Protect root tightly; separate leaves and intermediates |
| HTTPS only on public ingress | Backend hops remain plaintext/bypassable | Map every hop and verify peers |
| Sidecar mTLS with open direct backend | Callers bypass ingress policies | Network/IAM and backend authorization |
| Treating client-sent `X-Forwarded-Client-Cert` as truth | Spoofs client identity | Gateway strips/sets verified headers; backend trusts right boundary |
| Expired cert → HTTP fallback | Exposes credentials and enables MITM | Fail secure; fix renewal/issuer/trust |
| Dropping mTLS when policy service fails | Outages create bypass paths | Keep verified policies within TTL or reject |
| Public trust store for signing control configs | Too many issuers trusted for sensitive config | Dedicated anchors per purpose |
| Redirects forwarding `Authorization` header freely | Leaks bearer tokens to other domains | Restrict redirects, hosts, and credential forwarding |

### 18.1. A "private network" does not replace certificate validation

VPCs, namespaces, private DNS, or firewalls reduce reachability but do not prove endpoints aren't spoofed or other Pods aren't on the network. An internal compromised host can attack laterally. **mTLS + service identity + authorization** add layers network isolation cannot provide alone.

### 18.2. A "valid certificate" does not excuse skipping input validation

TLS can verify the right partner service; payloads can still be malicious. Bound request sizes, schemas, data, and actions. A compromised legitimate server can still send forged data or unauthorized commands.

### 18.3. HSTS does not fix disabled certificate verification

HSTS tells supporting browsers to prefer HTTPS for covered hosts, yet does not fix `verify=False` in backend clients, does not enforce authorization, and does not encrypt internal hops. Apply HSTS/subdomain preload only after evaluating operations and certificate management.

## 19. Failure modes and fail-secure choices

| Incident | Dangerous reaction | Safe reaction |
|---|---|---|
| Server cert mismatches hostname | `check_hostname=False` | Reject, fix SAN/endpoint config |
| CA missing from trust store | Auto-download root from peer | Verify/distribute anchor over trusted channel |
| Chain missing intermediate | Disable chain verification | Fix server chain, test with real clients |
| Expired cert | Allow HTTP or bad certs "temporarily" | Rotate/renew, verify before reopening |
| Revoked mTLS client cert | Keep allowing admin actions | Enforce revocation SLA/policy, verify roles |
| Issuing CA outage | Mint permanent shared cert/key | Use valid existing certs within TTL, restore CA |
| Partial trust store rollout | Enable `trust all` for old nodes | Phased cutover, handle offline nodes safely |
| Proxy TLS failure | Send user tokens to plaintext backend | Never perform unapproved downgrades |
| STS/PDP outage after mTLS | Treat connection as PERMIT | Halt sensitive tasks lacking authz decision |
| Clock skew | Disable cert expiry indefinitely | Fix time source or use designed recovery mode |
| Cert reload failure | Let service run unverified file/key | Keep valid policy-compliant cert, alert |
| Root CA compromised | Keep trusting old root indefinitely | Independent anchor recovery, revoke and swap bundle |
| Certificate pin error | Remove all pins/disable TLS verification | Controlled pin/anchor rotation |
| 0-RTT replay | Financial commands executed repeatedly | Block early data on non-idempotent operations |

**Fail secure** does not mean shutting down public resources whenever one CA hiccups. An already validly established channel can continue within designed bounds; never turn verification errors or missing permissions into default `allow`.

## 20. Test matrix SC01–SC28

| ID | Scenario | Expected outcome |
|---|---|---|
| SC01 | HTTPS client calls right host with valid chain | Peer verified, then app permissions checked |
| SC02 | Self-signed server cert absent from trust store | Rejected |
| SC03 | Server sends self-made root CA in handshake | Root does not auto-become an anchor |
| SC04 | Valid chain cert with wrong DNS SAN | Connection to intended hostname rejected |
| SC05 | Expired or pre-`notBefore` certificate | Rejected per time policy |
| SC06 | Missing intermediate or unbuildable chain | Never silently disables verification |
| SC07 | Leaf lacks server TLS usage/EKU | Rejected for invalid purpose |
| SC08 | Intermediate lacks CA constraints or issues out of scope | Path validation rejects |
| SC09 | Client connects by IP when cert has only DNS SAN | Name mismatch rejected per policy |
| SC10 | Client configured with `verify=False` in release | Build/review gate detects and blocks |
| SC11 | Client configured with `check_hostname=False` | Security config test blocks |
| SC12 | Connection switches SNI/hostname or redirects to another domain | Sends no credentials to out-of-policy peer |
| SC13 | Client holds valid mTLS cert with wrong workload URI | Resource server rejects |
| SC14 | Client workload has right identity but lacks action/resource rights | DENY, no side effects |
| SC15 | Unauthorized Pod requests SAN of `admin-api` | Issuer policy rejects CSR |
| SC16 | Low-privilege worker tries reading CA private key or another service's cert | RBAC/IAM/storage policy denies |
| SC17 | Staging cert presented to production API | Rejected for wrong trust domain |
| SC18 | Public ingress uses TLS while backend hop is plaintext | Review/runtime evidence detects and fixes per threat model |
| SC19 | Direct backend call bypassing mTLS gateway | Network/backend authorization still protects |
| SC20 | Client sends forged `X-Forwarded-Client-Cert` header | Does not become mTLS peer identity |
| SC21 | CA issues new leaf cert during service rotation | Clients hold right trust bundle and verify identity |
| SC22 | Root A→B rollout with offline nodes | Support/recovery path requires no `trust all` |
| SC23 | Replaying old trust bundle with retired root | Anti-rollback/policy blocks |
| SC24 | Root/intermediate private key compromise | Test revoke/anchor recovery procedure in test environment |
| SC25 | Revocation source unreachable | Enforce defined freshness/failure policy |
| SC26 | TLS 1.3 0-RTT with side-effect operations | Does not execute in violation of replay policy |
| SC27 | Valid cert paired with another tenant's token or object | API/DB blocks cross-tenant access |
| SC28 | Rollback after cert/ingress/mesh failure | Leaves no `verify=False`, plaintext listeners, or excess IAM rights |

### 20.1. What to observe in every test

1. **Trust anchor:** where did the client actually read it? Could responses/servers/env alter it?
2. **Handshake:** TLS version, certificate chain, SAN/identity, EKU, and timestamps.
3. **Authorization:** are workload/user actions, tenants, and resources checked?
4. **Data:** were credentials, payloads, or objects sent before TLS verification completed?
5. **Side effects:** did DB, queues, storage, IAM, or audits change after a rejected request?
6. **Runtime identity:** do active roles/pods/service accounts hold unexpected privileges?
7. **Lifecycle:** across restarts, failovers, renewals, and CA rollovers, do any unverified connections appear?
8. **Evidence:** collect redacted logs, cert metadata, policy versions, and test results; never record private keys.

**An `openssl s_client` command returning `CONNECTED` does not equal test PASSED.** Verify `Verify return code`, hostname, concrete trust anchor, and downstream API logic.

### 20.2. Sample evidence record

```text
TEST_ID: SC13
ENVIRONMENT: isolated staging, synthetic data
ACTOR: workload with valid test client certificate
TARGET: report-data API / report-42 of tenant-a
CERT_CHAIN: valid test CA; URI SAN belongs to an unauthorized workload
EXPECTED: TLS identity verifiable yet API authorization DENY
OBSERVED: <fill after testing>
TLS_EVIDENCE: <redacted cert SAN/EKU/trust bundle>
AUTHZ_EVIDENCE: <policy decision, actor/action/resource>
SIDE_EFFECT: <no unauthorized DB/queue/storage/audit changes>
RESULT: <PASS/FAIL>
OWNER: <executor>
```

Never mark PASS before running. Tests of CA rotation, revocation, mTLS, or fault injection must run in authorized environments with recovery plans. Never put production private keys in test documentation.

## 21. Practice scenario: multi-tenant payment and reporting system

A SaaS platform deploys:

- Browsers connect to `https://app.example.test` via a CDN with valid TLS.
- The CDN sends **plaintext HTTP** to the API gateway over an internal network.
- Billing API calls Payment API in Python with `verify=False` because internal certificates are self-signed.
- A private CA key sits in a Secret mountable by every worker.
- The internal issuer signs any SAN in a CSR without checking the service account.
- `report-worker` and `admin-api` share one client cert to "avoid rotating two."
- Payment API allows `refund` operations if the request arrives over mTLS, without checking roles or transactions.
- Clients verify cert signatures but skip SAN/hostname checks.
- A partner asks to add their root CA into the **global trust store** of the entire application.
- When a certificate expires, the runbook instructs "set `TLS_VERIFY=false` temporarily."
- The root CA is rotated by sending the new root over the same endpoint the client cannot yet verify.
- Applications lack failover/rollback tests and never inspect live listener/runtime certificates post-deploy.

### 21.1. Risk analysis

| Issue | Broken boundary | Improvement direction |
|---|---|---|
| Public TLS but plaintext CDN → gateway | Internal transit loses TLS protection | Re-encrypt/mTLS per threat model and verify upstream |
| `verify=False` in Billing | Cannot tell if calling real Payment API | Distribute trusted CA and enable hostname validation |
| CA private key shared with workers | Compromised worker can forge certs | Separate CA signing role/secret; issuer enforces policy |
| CSR allows arbitrary SANs | Callers can request `admin-api` cert | Validate identity/namespace/service before issuance |
| Worker/admin share cert | Loss of identity separation | Separate credentials, permissions, and rotation |
| mTLS ⇒ `refund` PERMIT | Confuses authentication with authorization | `refund` policy on actor/transaction/tenant |
| No hostname check | Accepts certs belonging to other services | Verify SAN/hostname against target |
| Partner root in global store | Expands system-wide trust scope | Per-adapter/partner trust bundle and approval |
| Runbook disables verification | Outage turns into MITM/bypass | Safe renewal, root rollover, and recovery |
| New root from untrusted source | Self-referential trust bootstrap | Update trust bundles via existing channel or independent recovery |
| No runtime inspection | Config file looks right while endpoint serves wrong cert | Live checks across hops and rollout versions |

### 21.2. Improved architecture

1. **Define TLS boundaries** for browser→CDN, CDN→gateway, gateway→Billing, Billing→Payment, and DB links.
2. **Segment trust domains by purpose**: public CAs for public endpoints, scoped workload CAs/trust bundles per environment and sensitivity.
3. **Authenticate servers properly** on all outgoing connections: chain, SAN, usage, validity, and hostname.
4. **Issue mTLS certs per workload**; issuers only sign identities permitted for that service account.
5. **Keep CA private keys off workers**; use tightly scoped issuer/service identities and auditing.
6. **Billing and Payment enforce authorization** on `refund`/transactions rather than relying solely on certificates.
7. **Scope partner CAs** to dedicated adapter/partner trust stores rather than letting every service trust new roots.
8. **Automate renewal and monitor expiry**; test hot reloads, cold starts, and CA outages.
9. **Maintain root rotation/compromise plans** with controlled overlap, bundle versioning, anti-rollback, and offline device handling.
10. **Run negative tests** SC01–SC28 and inspect live runtime certificates, IAM, and side effects.

### 21.3. Design exercises

**Exercise 1 — Certificate map.** Draw all connections across public ingress, gateway, Billing, Payment, report worker, database, and partners. Label issuer, trust store, SAN, identity, and TLS termination on each hop.

**Exercise 2 — mTLS authorization.** Write a policy allowing `report-worker` to call only `GET /reports/{id}` on granted resources; `admin-api` holds distinct permissions and cannot be impersonated via the worker's cert. Show how to test with real runtime identities.

**Exercise 3 — Root CA incident.** Assume an internal CA is compromised and 25% of workers are offline. Propose a revocation/recovery plan without enabling `trust all`, accounting for issued tokens/certs and delayed bundle delivery.

**Exercise 4 — Wrong SAN.** Client connects to `payments.internal.example`; server presents a cert for `reports.internal.example` under the same intermediate. Explain why a valid signature must still be rejected.

**Exercise 5 — Helper review.** An HTTP library enables retries and redirects automatically, forwarding `Authorization` from the old request to the new one. Describe the risk of leaking bearer tokens across domains and tests to prevent it.

### 21.4. Self-check questions

**1. Is a self-signed certificate secure?** It can fit when **provisioned as a trust anchor via a trusted channel with proper identity verification**, not simply because it is self-signed. Accepting arbitrary self-signed certificates is dangerous.

**2. If a client sees a valid certificate chain, can it skip hostname validation?** No. The chain verifies the issuer/path; hostname proves connection to the **exact intended target**.

**3. Can valid mTLS replace object-level authorization?** No. Certificates authenticate workloads, not permissions on individual invoices or payments.

**4. Does keeping a CA private key in an HSM eliminate risk?** No. Privileges to call `Sign` or issue unauthorized SANs can still be abused. Issuer policies and IAM are still needed.

**5. Can a new root sent by the server in its chain be trusted automatically?** No. Anchors must be trusted **independently** prior to verifying the connection.

**6. Do short-lived certs completely replace revocation?** Not automatically. They bound maximum credential lifetime, yet keys can still be abused while valid.

**7. If a service mesh enables mTLS, is the entire data path end-to-end TLS?** Not necessarily. Check termination points, bypass paths, egress, backends, and service-specific policies.

**8. When CA renewal fails, can we temporarily disable TLS verification?** No. Follow recovery runbooks that preserve boundaries; never open privileges upon verification errors.

## 22. Sample Architecture Decision Record (ADR)

> **ADR-SEC-COMM-004 — Certificates and trust anchors for secure communication**
>
> **Context:** A multi-tenant SaaS platform handles public HTTPS, internal mTLS, and partner APIs. Certs/CAs are managed inconsistently; some clients use `verify=False`, issuer rights are broad, and internal plaintext links exist.
>
> **Goal:** Protect every channel carrying credentials or sensitive data hop by hop; verify peer identities to authoritative trust anchors with right SAN/usage/environment; ensure cert/CA loss never causes bypasses.
>
> **Options:** (A) External HTTPS only, trust any internal cert; (B) Per-boundary TLS/mTLS, scoped trust stores, identity-enforced issuance, automated lifecycle; (C) Split CAs/infrastructure by high-risk domain atop B.
>
> **Decision:** Use B as baseline and C where blast radius warrants. Clients use trusted TLS stacks checking chain, hostname/identity, and purpose. mTLS authenticates workloads; action/resource authorization runs separately in API/data services.
>
> **Trust bootstrap:** Public HTTPS roots/CAs per OS/platform; internal CAs/trust bundles via verified provisioning channels. Never add peer-sent roots or put arbitrary partners into global trust stores.
>
> **Lifecycle:** Separate CA/leaf private keys, environment- and service-scoped issuers/roles, automated renewal, expiry monitoring, and revoke/rotation/compromise runbooks; versioned trust bundle updates and recovery.
>
> **Failure mode:** No `verify=False`, `trust all`, HTTP downgrades, or admin defaults when TLS/PKI/STS/PDP fail. Last-known-good state operates within bounded validity/policies without granting new rights.
>
> **Trade-offs:** More PKI automation, IAM, monitoring, rotation, and integration testing; in exchange for reduced MITM, workload impersonation, and blast radius from compromised CAs/secrets.
>
> **Evidence:** Tests SC01–SC28, runtime cert checks on all hops, real issuer/IAM identities, SAN/hostname validation, mTLS authorization, renewal failures, root rollovers, direct backend calls, and rollbacks.
>
> **Residual risks:** CA/root compromise, trust bundle mismanagement, TLS implementation bugs, compromised services holding valid certs, broad issuance rights, sidecar bypasses, clock skew, and revocation propagation lag. Assigned owners and review cadence.

## 23. Pre-deployment checklist

- [ ] Have you mapped **all TLS hops**, termination points, re-encryption points, and remaining plaintext segments?
- [ ] Does every client know its **permitted target** hostname/service identity up front rather than taking arbitrary endpoints from untrusted data?
- [ ] Does every TLS verifier use **independently bootstrapped trust anchors**, never downloading roots from unverified peers?
- [ ] Are public HTTPS and private workload/partner trusts scoped separately where needed rather than adding every CA to a global store?
- [ ] Are certificate chains verified for signatures, CA constraints, usage, validity, and policy-compliant algorithms via the TLS stack?
- [ ] Are hostname/DNS/IP SANs checked against expected targets, without relying on Common Name as a general fallback?
- [ ] Are mTLS client certificates required on sensitive endpoints and URI/DNS identities checked against policy?
- [ ] Is TLS authentication separated from **authorization on actions/resources/tenants**?
- [ ] Do production clients avoid `verify=False`, `CERT_NONE`, `trust-all`, and `check_hostname=False`?
- [ ] Do clients never downgrade to HTTP when TLS verification/CA/renewal fails?
- [ ] Are TLS version/cipher policies verified, disallowing weak legacy protocols?
- [ ] With 0-RTT, are operations with side effects blocked from violating replay policies?
- [ ] Do ingress/CDN/sidecars reject client-spoofed identity headers, and do backends block direct-call bypasses?
- [ ] Do issuers verify CSRs/SANs/namespaces/service accounts, refusing to issue leaf/CA certs to unauthorized actors?
- [ ] Are private CA keys kept off regular workers, with Secrets/issuer IAM protected under least privilege?
- [ ] Have Kubernetes Secrets, Pod mount permissions, RBAC, and node/backups been evaluated, recognizing Base64 is not encryption?
- [ ] Do leaf, intermediate, and trust-anchor certs have clear owners, purposes, scopes, and environments?
- [ ] Are automated renewal, hot-reload checks, expiry tracking, and handshake-failure alerts in place?
- [ ] Are revocation policies, acceptable propagation lags, and status-unavailability behaviors defined?
- [ ] Does root rotation include trust-bundle distribution, bounded overlap, offline agent handling, and anti-rollback?
- [ ] Does root compromise have an independent recovery channel so old roots are not trusted indefinitely?
- [ ] Are certificates/keys kept separate across admin, worker, staging, production, or sensitive tenants unless justified?
- [ ] Do redirects, proxies, and outbound HTTP clients avoid forwarding credentials to unauthorized hostnames?
- [ ] Do negative tests cover wrong SAN, wrong EKU, expired cert, forged root, wrong workload identity, wrong tenant, and direct backend calls?
- [ ] Do tests inspect DB/queue/storage **side effects** and audits after rejections, not just TLS handshakes?
- [ ] Are there ADRs, owners, post-rollout/rollback runtime checks, and trust-boundary review schedules on architecture changes?

**Takeaway:** A certificate does not create trust simply because it is signed; signatures must validate along a **chain to a protected trust anchor**, bound to the **exact peer identity, purpose, validity, and usage policy**. TLS protects transit segments; mTLS authenticates workloads; neither **replaces authorization** over data and actions. Protect trust stores, restrict issuer and private-key rights, manage cert lifecycles, test rejection paths, and never open `verify=False` during operational incidents. That is how secure communication shrinks the attack surface and keeps localized failures from turning into system-wide access.
