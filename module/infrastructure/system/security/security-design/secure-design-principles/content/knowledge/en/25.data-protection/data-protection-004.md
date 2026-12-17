# Encryption in Transit

## Learning Objectives

After this lesson, you will be able to:

1. Describe **data in transit** and threats when data traverses networks, including private networks, proxies, service meshes, message brokers, and external provider connections.
2. Distinguish **transport encryption (confidentiality)**, **integrity**, **peer authentication**, **authorization**, and **end-to-end content protection**; avoid treating TLS as a silver bullet for every security layer.
3. Explain the role of **TLS**, certificate validation, hostnames/SANs, trust anchors, cipher suites, session keys, and forward secrecy; understand considerations for TLS 1.3, TLS 1.2, and HTTP/3.
4. Identify **TLS termination** points, hops carrying plaintext, and where TLS/mTLS is needed across gateways, services, databases, brokers, object storage, or cloud providers.
5. Design communications to **fail securely**: never disable certificate verification, never downgrade to HTTP on error, and never accept arbitrary client identities or issuers.
6. Manage certificate and key issuance, rotation, and revocation, protect telemetry, and ensure actual deployments match architectural diagrams.
7. Write positive/negative test cases, build threat models, inspect sample configurations, and document ADRs/checklists prior to deployment.

## 1. Scenario: HTTPS at the Edge Does Not Protect Every Network Segment

A multi-tenant SaaS platform stores contracts. The engineering team enabled HTTPS between the browser and the API Gateway and concluded "all data is encrypted in transit." Actual topology:

```text
Browser ── HTTPS ──> API Gateway ── HTTP ──> Documents API
                                             │
                                             ├── HTTP ──> Search Service
                                             ├── plaintext TCP ──> Redis
                                             ├── non-TLS DB protocol ──> DB
                                             └── Broker connection ──> Queue
                                                                        │
                                                                        ▼
                                                                  Export Worker
```

The browser shows a padlock icon, yet the API Gateway decrypts the payload and forwards **plaintext HTTP** to the backend. If a proxy, host, workload with traffic-inspection capability, or network configuration is altered, contract contents and tokens can be read or tampered with across unprotected hops.

Even if every hop uses TLS, a service authorized to decrypt and process plaintext can still intentionally or accidentally send data to the wrong recipient. **Encryption in transit protects the channel; it is not a substitute for business authentication, resource authorization, or limiting shared data.**

> **Design question:** Through which hops does data travel from principal A to B? At each hop, **who verifies peer identity, who can see plaintext, and what happens if channel verification fails?**

That is the focus of **Encryption in Transit** within **Data protection**, tied to secure by default, defense in depth, identifying trust boundaries, and reviewing architecture before deployment.

## 2. What Is Data in Transit?

**Data in transit** is information actively moving across a communication channel between processes, hosts, services, devices, or trust zones. It encompasses not only browser HTTP, but also:

- API connections over HTTPS, gRPC, WebSocket, or HTTP/3.
- Connections from application services to databases, caches, or message brokers.
- Replication between database nodes or across data centers.
- Traffic over VPNs, private peering, cloud private endpoints, and service meshes.
- Data exchanged with email, payment, OCR, or analytics providers.
- Administrative flows such as CI/CD, remote access, backup transfers, and health/metrics APIs.
- Tokens, cookies, session identifiers, webhook payloads, credentials, and request metadata.

### 2.1. Security Objectives to Separate

| Property | What Must Be Protected | Example Risk If Missing |
| --- | --- | --- |
| **Confidentiality** | Outsiders cannot read payloads on that channel segment | HTTP tokens or profiles observed on the wire |
| **Integrity** | Receiver detects unintended message modification | Amounts, document IDs, or headers altered in flight |
| **Peer authentication** | Client knows it reached the right server; server can verify client when needed | Connecting to a spoofed endpoint |
| **Replay resistance** | Prevent unauthorized reuse of messages/operations per use case | Repeating a money transfer or export trigger |
| **Authorization** | Whether caller is permitted to perform action on resource | Valid TLS yet user reads another tenant's data |
| **Availability** | Channel operates reliably when needed | Expired certificates or botched key rotations cause outages |

Modern TLS provides **encryption, PKI/config-based server authentication, and connection integrity** when used properly. TLS can authenticate clients via mTLS, yet **it does not understand document read rights or transaction approvals**.

Nor does TLS prevent replay at the **business layer**: an authenticated client can still resend the same request, or a request may retry unexpectedly. You still need nonces, job IDs, idempotency keys, state checks, and feature-level authorization.

### 2.2. Do Not Confuse the Three Data States

| State | Examples | Typical Protection Layer |
| --- | --- | --- |
| **At rest** | DB tables, object files, backups | Storage encryption, access controls, retention |
| **In transit** | Requests/responses or replication over network | TLS/mTLS, peer validation, network controls |
| **In use** | Payloads inside a process after TLS decryption | Isolation, least privilege, memory handling, input/output checks |

HTTPS at an API Gateway does not keep data encrypted inside gateway memory. Disk encryption on a database does not mean app-to-DB queries use TLS.

### 2.3. Sensitive Data Often Appears in Unexpected Places

It is not only request bodies that are sensitive. Cookies, `Authorization` headers, query strings carrying tokens, resource paths, account identifiers, tenant metadata, error messages, or search queries can all expose information.

Even when HTTPS encrypts application payloads, **IP addresses, timing, packet sizes, and traffic patterns** may remain observable at network vantage points. Depending on protocols and settings, DNS lookups and hostnames/SNI can leak metadata. Never promise "TLS makes all metadata secret."

## 3. Threat Model: Who Can Observe or Alter the Wire?

A useful threat model does not assume only "an attacker on public Wi-Fi"; it examines **every component sitting along the data path**.

### 3.1. Possibilities to Evaluate

1. An adversary controls a public network segment or untrusted Wi-Fi.
2. A host or proxy inside a private subnet is compromised or configured to log traffic broadly.
3. DNS, service discovery, or routing returns an unexpected endpoint.
4. A compromised internal workload (via RCE) sends requests to another API that **fails to authenticate peers**.
5. TLS termination happens at a load balancer; the next hop runs in plaintext.
6. A legitimate proxy reads plaintext and logs full bodies/headers.
7. A client is configured to skip certificate checks, enabling spoofed endpoints.
8. A certificate/key is leaked or an issuer signs a certificate for the wrong identity.
9. A webhook, queue consumer, or SDK sends credentials to a caller-specified host.
10. An application uses proper TLS yet still suffers from BOLA/BFLA, SSRF, or mass assignment.

### 3.2. Example Attack Path

```mermaid
flowchart TD
    Client["Legitimate client"]
    Edge["Gateway: TLS termination"]
    Service["Documents API"]
    DB[("Documents DB")]
    Attacker["Attacker on node/proxy<br/>with observation access"]

    Client -->|"HTTPS: protected on this hop"| Edge
    Edge -->|"Plaintext HTTP: risky"| Service
    Service -->|"Unverified TLS connection"| DB
    Attacker -. "Reads/alters traffic if network privileges attained" .-> Service
```

This diagram illustrates an **architectural assumption flaw**, not a claim that all private networks are trivially sniffable or anyone in a VPC can read all traffic. Real feasibility depends on topology, isolation, IAM, hypervisors, and control planes; what to avoid is **relying solely on an immutable-private-network assumption for content confidentiality**.

### 3.3. From Security Goals to Controls

| Target to Protect | Risk | Control |
| --- | --- | --- |
| Browser login tokens | Credential theft on network | Verified HTTPS, `Secure` cookies, HSTS where appropriate |
| Gateway-to-backend requests | Read/tamper after TLS termination | TLS or mTLS on that hop; proxy trust policy |
| Client connecting to fake DB | Endpoint spoofing, DB credential theft | DB TLS, server identity and CA/hostname verification |
| Internal API | Workload spoofing caller | mTLS or audience-scoped access tokens + AuthZ |
| Webhooks from providers | Forged payloads, replay | TLS and protocol signature/MAC, timestamp/idempotency |
| Broker / worker | Unauthorized consumer reads payload | TLS, broker ACLs, job grants, minimal payloads |
| Third-party service | Data sent over secure channel to wrong recipient | TLS peer validation, destination allowlist, data minimization |

**Encryption and authorization must work together.** Valid TLS to a provider does not prove that provider should receive entire customer profiles.

## 4. At What Level Does TLS Operate?

**Transport Layer Security (TLS)** is a protocol protecting a network communication channel. In the standard model, client and server perform a handshake, authenticate necessary identities, and establish session keys; application data is then protected with integrity-checked encryption.

### 4.1. Conceptual Handshake Model

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as HTTPS Server
    C->>S: ClientHello (versions / capabilities / key share)
    S-->>C: ServerHello + certificate and appropriate handshake proof
    Note over C,S: Both sides derive session keys per protocol
    C->>C: Verify trust chain, SAN, validity, policy
    C->>S: Complete authenticated handshake
    S-->>C: Application data protected by TLS
    C->>S: Encrypted + integrity-checked request
```

This diagram is **simplified** and does not depict exact message ordering or per-message encryption coverage of TLS 1.2 vs. TLS 1.3. In implementation, always use a **maintained TLS library** rather than building custom handshakes or cipher protocols.

### 4.2. Server Authentication and Certificate Chains

When a client opens `https://api.example.invalid`, merely seeing a certificate is insufficient. Clients typically need to check:

- **Trust anchor:** Chain terminates at a root/trust anchor explicitly trusted by the client for this use case.
- **Path validation:** Signatures, intermediate certificates, and constraints are valid.
- **Validity window:** Certificate falls within valid timestamps per clock/policy.
- **Target name (SAN):** The DNS name or IP the client intends to reach matches the certificate identity per verification profile.
- **Key usage/EKU and algorithms:** Certificate is valid for server authentication and meets cryptographic policy.
- **Revocation status where applicable:** CRL/OCSP mechanisms or alternative controls per platform/risk; understand behavior when revocation checks cannot complete.
- **Handshake proof:** Peer actually proves possession of the corresponding private key per protocol.

A chain signed by a trusted CA is **insufficient** if the certificate belongs to a different hostname. Never skip SAN checks simply because a DNS name or IP "looks internal."

### 4.3. Signatures, Encryption, and Integrity Differ

- **Certificate/handshake signatures** verify authority and bind public keys to peer identities.
- **Session keys** protect traffic transmitted over the connection post-handshake.
- **Authenticated encryption/integrity** detects unintended modifications.
- **The application** must still validate inputs, actions, tenants, resources, and business state.

Do not confuse "a certificate holds a public key" with "each request payload is encrypted directly with the certificate's public key." TLS performs key exchange and record protection per the negotiated protocol version and cipher suite.

### 4.4. Forward Secrecy

Modern TLS configurations using appropriate ephemeral key exchanges can provide **forward secrecy**: future compromise of the server's long-term private key does not automatically decrypt past sessions properly protected by that mechanism.

This **does not protect** plaintext already logged, data read at an endpoint, or session keys extracted from a live session. Nor does it guarantee every legacy TLS 1.2 setup has forward secrecy; actual handshake/cipher suite configuration matters.

## 5. TLS 1.3, TLS 1.2, and Version Policy

TLS 1.3 is the preferred modern choice when supported by clients and servers. Some systems require TLS 1.2 compatibility with approved cipher suites and settings. Obsolete TLS versions should not be kept indefinitely merely because one legacy client lacks an upgrade plan.

| Topic | TLS 1.3 | TLS 1.2 |
| --- | --- | --- |
| **Direction** | Modern design removing many insecure legacy options | Can be secure if configured carefully |
| **Cipher suites** | Modern AEAD-only selections | Many legacy options; requires strict policy |
| **Key exchange** | Modern handshake with (EC)DHE/PSK per profile | Depends on cipher suites and specific configuration |
| **Forward secrecy** | Standard with ephemeral key exchange; note PSK/resumption modes | Must select key exchanges providing forward secrecy |
| **0-RTT early data** | Supported under suitable conditions; carries replay risk | Not a TLS 1.3 early-data mechanism |
| **Operations** | Review supported versions/cipher suites and compatibility | Must disable weak ciphers and insecure renegotiation per platform |

**Do not set "TLS 1.3 only" unconditionally** for every system without checking real clients, organizational policy, and compatibility needs. Yet never silently re-enable old TLS versions or weak ciphers to resolve an outage. Any fallback decision must be explicit, with an owner, expiration date, and tests.

### 5.1. Downgrade and Fallback

If a client attempts TLS and fails, automatically falling back to HTTP/plaintext is **fail-open**. A system may permit TLS 1.2 and 1.3 per policy, yet must never drop to unencrypted connections or skip certificate verification because "the destination is inside the VPC."

### 5.2. TLS 1.3 0-RTT and Replay

Some TLS 1.3 deployments support **early data (0-RTT)** on resumed sessions. Early data can be replayed under the protocol's threat model; **never use it for non-idempotent mutations** without application-layer replay protection and proper handling configuration.

For example, `POST /refunds/approve`, `POST /users/grant-role`, or payment creation is not automatically replay-safe merely because it runs over TLS 1.3. Policies should disable or reject early data on sensitive operations, or enforce application-level replay protection.

### 5.3. Session Resumption, Caches, and Keys

TLS session resumption reduces handshake overhead yet requires operational controls: key/ticket lifetimes, rotation, permitted environments, and revocation handling. Never emit session tickets/PSKs into logs or shared configs unnecessarily; never treat a resumed TLS session as perpetual business authorization.

## 6. HTTPS in Browsers and Web Applications

**HTTPS = HTTP over TLS**, with domain/identity verified appropriately. Applications handling accounts, tokens, or personal data should serve APIs and sensitive resources over HTTPS.

### 6.1. HTTP-to-HTTPS Redirects: Mind the First Request

An HTTP route returning `301/308` to redirect to HTTPS improves usability, yet the **initial HTTP request** can still be observed or altered before the redirect. Never place credentials or sensitive data into an HTTP request assuming a redirect protects them retroactively.

For appropriate websites, **HTTP Strict Transport Security (HSTS)** instructs browsers aware of the policy to use only HTTPS for a declared duration. Preloading carries distinct requirements and operational consequences; **never enable `includeSubDomains` or preload** until verifying all subdomains and long-term TLS maintenance capabilities.

### 6.2. Mixed Content

An HTTPS page loading scripts, iframes, or sensitive resources over HTTP creates an attack vector. Modern browsers enforce mixed-content rules, yet applications should still **eliminate unnecessary HTTP URLs** and audit deployed assets and API endpoints.

Never rely on "the browser will block it" for critical dependencies. Webviews, mobile clients, or proxy environments may behave differently.

### 6.3. Cookies, Tokens, and Transport Paths

- Session cookies require `Secure` when sent strictly over HTTPS; `HttpOnly` and `SameSite` address distinct threats in the threat model.
- Avoid bearer tokens in query strings, as URLs appear in logs, analytics, referrers, and browser history.
- Never transmit OAuth refresh tokens, session secrets, or service credentials to out-of-contract origins.
- Validate redirect targets so credentials never leak to external hosts.
- Evaluate CSP, CSRF, XSS, and output encoding independently: **TLS does not cure application vulnerabilities**.

### 6.4. CORS Does Not Replace Encryption or Authorization

CORS is a browser mechanism controlling certain cross-origin JavaScript resource accesses; it does not verify business permissions of non-browser callers. An API with "correct" TLS and CORS still needs AuthN/AuthZ, quotas, and input/output validation.

### 6.5. HTTP/2 and HTTP/3

HTTP/2 typically runs over TLS in browsers; HTTP/3 uses QUIC, integrating TLS 1.3-based cryptographic protection within the QUIC layer per protocol. Across every transport:

- Verify proper server identity and destination.
- Inspect hops behind proxies/edge tiers.
- Manage certificates/keys and HTTP request security.
- Never equate "using HTTP/3" with "everything all the way to the database is encrypted."

## 7. TLS Termination, Re-Encryption, and Trust Boundaries

A design claiming "HTTPS from the Internet to our system" must clarify **where TLS terminates**. Components like CDNs, API Gateways, load balancers, ingress controllers, and service-mesh proxies may terminate TLS to route, inspect policies, cache, or record telemetry.

### 7.1. Three Connection Models

```mermaid
flowchart TD
    subgraph M1["Model A: Edge TLS, plaintext backend"]
      A1["Client"] -->|"HTTPS"| A2["Load balancer"]
      A2 -->|"HTTP"| A3["Backend"]
    end
    subgraph M2["Model B: Hop-by-hop TLS"]
      B1["Client"] -->|"HTTPS"| B2["Gateway"]
      B2 -->|"New TLS or mTLS"| B3["Backend"]
      B3 -->|"Verified TLS"| B4["Database"]
    end
    subgraph M3["Model C: TLS passthrough"]
      C1["Client"] -->|"TLS connection"| C2["TCP proxy"]
      C2 -->|"Forwards TLS bytes"| C3["Backend TLS endpoint"]
    end
```

| Model | Advantages | Risks / Tradeoffs |
| --- | --- | --- |
| **Edge TLS, plaintext backend** | Simple; proxy can inspect HTTP | Plaintext hop must be threat-modeled and explicitly accepted; do not call "end-to-end TLS" |
| **Hop-by-hop TLS** | Each network segment has policy-enforced channel protection | Gateway/backend still see plaintext; requires managing multiple identities/certificates |
| **TLS passthrough** | Proxy does not decrypt application payloads | Limits Layer-7 inspection/routing and centralized policy enforcement |
| **Application-layer end-to-end encryption** | Keeps contents confidential from intermediaries among a narrower recipient set | Key ownership, search, recovery, audit, DLP, and workflows become much harder |

No single configuration fits every application. Decisions must reflect **where plaintext is permitted to appear, where authorization is enforced, which data needs protection, and operational capacity**.

### 7.2. Re-Encryption Is Not One End-to-End TLS Session

In the model:

```text
Browser --[TLS session 1]--> Gateway
Gateway --[TLS session 2]--> Documents API
Documents API --[TLS session 3]--> DB
```

The Gateway is permitted to see plaintext between session 1 and session 2; the Documents API sees data between sessions 2 and 3. Each hop must authenticate its peer independently. The accurate term is **hop-by-hop TLS**, not end-to-end encryption to the database meaning only the browser and DB can read data.

### 7.3. Questions at Termination Points

1. Which component holds the private keys and certificates?
2. From which Secret Manager/KMS or config are certificates loaded? Who has read access?
3. Can the termination point inspect bodies, cookies, tokens, account numbers, or tenant info?
4. Is the proxy configured to log request/response bodies, headers, or URL tokens?
5. Does the next hop enforce TLS/mTLS and **server identity validation**?
6. How does the backend receive verified caller identity? Does it blindly trust raw `X-User-Id`?
7. Are there routes bypassing the protected proxy?
8. When the proxy or cert renewal fails, does the system fail closed or degrade to unauthenticated HTTP?

### 7.4. Forwarded Identity Is Not Automatically Trustworthy

Once a Gateway authenticates a user, it may attach metadata for the backend. Yet if the backend also accepts direct connections and trusts `X-User-Id`/`X-Tenant-Id` headers from any internal caller, an attacker can spoof identities.

Designs must strip/overwrite client-supplied identity headers, authenticate the Gateway or use integrity-protected context, and ensure backends still enforce **action, tenant, and resource** checks. TLS protects **how headers travel**, not whether header claims are truthful.

## 8. mTLS: Authenticating Both Sides in Service-to-Service Traffic

**Mutual TLS (mTLS)** adds client certificate verification alongside server verification. It is valuable for workload-to-workload communication requiring strong service identity, especially across trust boundaries and in automated certificate-issuance infrastructure.

### 8.1. What mTLS Proves

```text
Data API receives a connection from "preview-worker-prod"
  → TLS policy verified the client certificate and matching identity.

What can be concluded: peer proved possession of a workload identity trusted by policy.
What CANNOT be concluded automatically:
  - Does the end actor have permission to export the document?
  - Which tenants may the worker read?
  - Has the job expired or been cancelled?
  - Does the read match the permitted data category?
```

If an internal root CA issues certificates to many workloads, Data API cannot merely check "signed by CA" and grant admin rights. It must bind **SAN/workload identity, trust domain, environment, audience, operation, and resource grants**.

### 8.2. Server and Client Certificates Have Distinct Purposes

| Certificate | Verifying Party | Purpose |
| --- | --- | --- |
| Server certificate | Client or proxy client | Confirm connection reaches right server/trust domain |
| Client certificate | Server or mTLS terminator | Authenticate client peer/workload |
| CA / intermediate certificate | TLS verifier during path validation | Establish trust chain with appropriate constraints/usage |

Never allow service A's certificate to masquerade as service B's when policy requires distinct identities; never reuse a single private key across all workloads for convenience.

### 8.3. Identity Mapping and Delegation

Suppose `export-worker-prod` calls Data API. Data API should:

1. Verify the peer is a workload permitted to call the service.
2. Verify a **job grant** from a trusted issuer with `sub` or holder binding matching the workload.
3. Verify the grant targets Data API, not Admin API.
4. Check action, tenant, resource, expiry, and job state.
5. Run scoped queries/operations rather than `SELECT *` across all tenants.
6. Audit the initiating actor, executing workload, and outcome without logging raw tokens.

A secure mTLS channel can still be abused by an authenticated workload for unauthorized actions. **Peer authentication and function/resource authorization do not replace one another.**

### 8.4. A Service Mesh Is a Tool, Not Automatic Proof

A mesh may automate mTLS and cert rotation. Verify:

- Does the mesh enforce strict mTLS or allow plaintext fallback?
- Which traffic truly traverses sidecars/proxies? Are bypass paths possible?
- How are workload identities bound to namespaces/service accounts?
- Do authorization policies restrict **caller, destination, and action**?
- Who can modify mesh trust policies or spoof identities?
- At which proxies are requests decrypted, and are raw payloads logged?

Cluster-wide mTLS where every workload can invoke `/admin/*` still leaves authorization vulnerabilities even with encrypted transport.

## 9. Database Connections Need Dedicated Protection

An application serving HTTPS on the frontend may still connect to its database in plaintext. Especially in multi-tenant data platforms, inspect **driver/client configurations**, server enforcement, and paths through proxies/connection poolers.

### 9.1. Diagram

```text
Client --HTTPS--> API --TLS--> DB Proxy --TLS--> DB
                          |                  |
                     TLS termination     DB permissions
```

If a DB proxy terminates TLS and opens plaintext connections to the DB, never assume that second hop is inherently safe. If the DB supports TLS yet the app **skips CA/hostname verification**, a spoofed endpoint may be accepted depending on topology.

### 9.2. Configurations to Audit

| Item | Question |
| --- | --- |
| Driver TLS support? | Is traffic actually encrypted, or does the server merely support TLS? |
| Server TLS enforcement? | Does the server reject non-TLS clients for required use cases? |
| Certificate validation? | Does the client verify CA/trust anchor and hostname per driver? |
| Connection string | Do modes like `prefer`/fallback permit plaintext silently? |
| Proxy / pooler | Does every hop enforce TLS and identity validation? |
| DB credentials | Are passwords/tokens ever sent before establishing a protected channel? |
| Role / tenant scope | Does the DB account hold overly broad rights despite valid TLS? |
| Rotation | When DB certificates/CAs rotate, do clients update trust stores cleanly? |

### 9.3. PostgreSQL Client Policy Example

In PostgreSQL/libpq, `sslmode=verify-full` instructs the client to verify both certificate trust chain and server hostname. Conceptual example:

```text
host=db.prod.example.invalid
port=5432
dbname=documents
user=documents_app
sslmode=verify-full
sslrootcert=/etc/trust/approved-db-ca.pem
```

Paths and CA files must come from managed configuration; never embed passwords into connection strings that get logged. This is a **libpq example**; other drivers, proxies, and cloud providers differ—consult documentation for the exact product in use.

Modes like `require` do not necessarily enforce **full hostname verification** in every driver. Never infer from "SSL enabled" that every channel property is satisfied.

### 9.4. Transport Encryption Does Not Replace DB Roles / RLS

If a worker connects with DB superuser credentials, TLS merely encrypts how its queries travel; it does not stop the worker from reading every table. Use narrow identities/roles, data-owner APIs, and per-tenant/resource constraints.

### 9.5. Replication and Backup Transfers

Replication streams, bulk restores, exports/imports, and backup transfers also carry sensitive data, often over separate channels and credentials. Never encrypt only **application query traffic** while ignoring admin/DR paths.

These paths may use TLS, VPN, IPsec, or equivalent protections; however, verify peer identities, key lifecycles, access policies, and restore privileges independently.

## 10. Message Brokers, Caches, and Stream Processors

A message broker inside a private subnet is still a network service. Producers and consumers exchange events carrying PII, IDs, secret references, or job grants; plaintext connections or broad ACLs expose messages to reading, tampering, or spoofing.

### 10.1. Three-Layer Protection

1. **Transport:** TLS to broker/service endpoints; certificate validation and mTLS where needed.
2. **Identity and broker ACLs:** Which principals/workloads may publish/subscribe to which topics/queues?
3. **Application data / authz:** Minimal schemas and payloads; consumers verify jobs/actions/tenants and enforce anti-replay/idempotency.

| Scenario | What TLS Helps With | What TLS Does Not Solve |
| --- | --- | --- |
| Producer connects to broker | Encrypts and verifies broker, optionally auths client | Whether producer may publish to this topic |
| Consumer receives event | Protects broker–consumer hop | Whether event represents a still-valid job |
| DLQ stores message | Protects enqueue/dequeue transit | At-rest data, retention, and who can read the DLQ |
| Broker replication | Protects inter-broker traffic per config | Admin permissions and replication storage |
| Redis cache over TLS | Protects client–cache channel | Cache keys/values and ACL/tenant isolation |

### 10.2. Minimal Event Example

```json
{
  "eventType": "document.export.requested.v1",
  "eventId": "evt-302",
  "jobId": "job-903"
}
```

Never push raw private keys, session tokens, or full customer profiles onto queues just because "TLS is enabled." Brokers, consumers, DLQs, logs, and backups can retain copies after the TLS hop decrypts.

### 10.3. TLS May Terminate at Broker/Proxy

For broker clusters, inspect producer→broker, broker→broker, broker→consumer, and connector→sink; each hop may authenticate differently. Enabling a TLS listener **does not prove clients actually use it** if a plaintext listener remains open.

### 10.4. Caches Do Not Enforce Authorization Automatically

Redis with TLS and a private endpoint, yet using `document:<id>` keys without tenant/user isolation, can still serve wrong-tenant data. That is a policy/cache-scope failure, not a network confidentiality bug.

## 11. Cloud, Private Endpoints, and VPNs

PrivateLink/private endpoints, VPC peering, VPNs, or dedicated interconnects limit routing and reduce external exposure. Yet **private IPs are not proof of encryption**, and private connectivity **does not verify authorization at the resource server**.

### 11.1. Three Layers to Verify

| Layer | Checks |
| --- | --- |
| **Network path** | Permitted sources, destinations, routes, and ports |
| **Transport** | TLS or approved protective protocol; peer identity verification |
| **Resource policy** | Which operations the principal may invoke on objects/tenants/keys |

A workload reaching object storage over a private endpoint **is not automatically authorized to read every object**. Conversely, an overly broad IAM role with `GetObject` remains dangerous even over a private HTTPS path.

### 11.2. Do Not Treat VPNs as an Unconditional Trust Boundary

VPN-connected users gain network reachability, yet endpoints may carry malware or compromised accounts. APIs still require session/workload identity and authorization; each hop still needs proper evaluation.

### 11.3. Hybrid / Cloud-to-Cloud

Traffic crossing cloud load balancers, private peering, service gateways, and provider endpoints may pass through multiple termination points, routes, and credentials. Map the entire **source → middleboxes → destination** chain; never assume a "cloud backbone" label guarantees every hop meets your TLS requirements.

### 11.4. Egress Is the Reverse Side of Protection

A worker allowed HTTPS egress to arbitrary hosts can exfiltrate data to an unauthorized server. TLS to an **attacker-controlled server** merely delivers stolen data over an encrypted tunnel.

Enforce destination allowlists, egress policies, SSRF controls, request/payload limits, signed grants, and auditing. **TLS verifies you are talking to the chosen host; it does not verify that host is authorized to receive the data.**

## 12. TLS Differs from Application-Layer End-to-End Encryption

### 12.1. Hop-by-Hop Encryption

```text
Sender --TLS--> Gateway --TLS--> Service --TLS--> Storage API
            plaintext      plaintext     plaintext
            at Gateway     at Service    at storage endpoint
```

In this model, intermediaries are permitted to decrypt to enforce business logic. It suits many server-side systems provided permissions, logs, and data at plaintext-handling nodes are properly secured.

### 12.2. End-to-End Encryption in the Stricter Sense

If the requirement is that **only the sender and final recipient can decrypt content**, the application must design content-layer encryption with matching key ownership and distribution. Gateways/servers may see only content ciphertext, though metadata and certain operations may still be visible.

Never call a system "end-to-end encrypted" merely because:

- Browser→Gateway uses HTTPS.
- Gateway→Backend re-encrypts.
- The DB enables encryption at rest.
- An intermediate service still receives plaintext and holds decryption keys.

### 12.3. Define Who Can Decrypt

| Architecture | Who Can View Content? | Tradeoffs |
| --- | --- | --- |
| HTTPS + server-side processing | Services/servers permitted to process plaintext | Easier search/analytics; demands strict isolation and AuthZ |
| Hop-by-hop TLS + encrypted storage | Hop proxies/services and parties with decrypt rights | Transport and storage protections are distinct |
| Client-side content encryption | Parties holding content keys (per protocol) | Harder search, recovery, moderation, and server-side workflows |

Choosing E2EE impacts retention/recovery, group sharing, search, data compliance, and incident response. Never add "E2EE" to marketing or ADRs unless key management genuinely proves that property.

## 13. TypeScript/Node.js Example: HTTPS Client Verifying the Server

The example below illustrates a backend calling an internal HTTPS service while explicitly trusting an **approved CA**. It does not decide which documents the caller may read; authorization must still be enforced by the receiving service.

### 13.1. HTTPS Client Without Disabling Certificate Verification

```ts
import https from "node:https";
import { readFileSync } from "node:fs";

const approvedCa = readFileSync("/etc/trust/documents-ca.pem");

const clientAgent = new https.Agent({
  ca: approvedCa,
  minVersion: "TLSv1.2",
  rejectUnauthorized: true
});

async function fetchDocumentSummary(
  verifiedDocumentId: string,
  accessToken: string
): Promise<string> {
  // Destination URL comes from trusted config, not from request body.
  const url = new URL(
    "/internal/documents/" +
      encodeURIComponent(verifiedDocumentId) +
      "/summary",
    "https://documents.prod.example.invalid"
  );

  return new Promise((resolve, reject) => {
    const req = https.request(
      url,
      {
        method: "GET",
        agent: clientAgent,
        headers: {
          Authorization: "Bearer " + accessToken,
          Accept: "application/json"
        },
        timeout: 5000
      },
      (res) => {
        if (res.statusCode !== 200) {
          res.resume();
          reject(new Error("Upstream request rejected"));
          return;
        }

        const chunks: Buffer[] = [];
        let length = 0;
        const MAX_BYTES = 1024 * 1024;

        res.on("data", (chunk: Buffer) => {
          length += chunk.length;
          if (length > MAX_BYTES) {
            req.destroy(new Error("Response too large"));
            return;
          }
          chunks.push(chunk);
        });
        res.on("end", () =>
          resolve(Buffer.concat(chunks).toString("utf8"))
        );
        res.on("error", reject);
      }
    );

    req.on("timeout", () => req.destroy(new Error("Timeout")));
    req.on("error", reject);
    req.end();
  });
}
```

**Explanation and limitations:**

- The hostname comes from a configured URL; Node's TLS client performs standard server verification when verification is enabled. Ensure runtime/agent configs never override this behavior.
- `ca` contains the public CA certificate trusted for this use case, **not a private key**. The file and CA update mechanism must be governed.
- `minVersion: "TLSv1.2"` is an **illustrative compatibility floor**; require TLS 1.3 if supported by the environment and policy. Never re-enable weak TLS to "fix" errors.
- Never place `accessToken` in logs, URL queries, or error messages. Tokens must have the right audience/scope for the caller, and the receiving service must verify them.
- The function returns JSON as a string to focus on TLS; production code needs schema parsing, response limits, retries, status checks, redirect rules, and data validation per contract.
- This example does not auto-follow redirects. If redirects are added, validate every target and **never forward Authorization headers to different origins**.

### 13.2. Anti-pattern: Disabling TLS Verification

```ts
// DO NOT USE: weakens channel protection.
const unsafeAgent = new https.Agent({
  rejectUnauthorized: false
});
```

Similarly, never set `NODE_TLS_REJECT_UNAUTHORIZED=0` on a process, fall back to HTTP, or write "SSL error ignored" in production. Fix chains, hostnames, clocks, or trust stores at the **root cause**.

### 13.3. Arbitrary Trust Stores Are Also Dangerous

If callers can supply `caUrl` or `certificatePem` and the server trusts them for the connection, attackers can inject their own CA and point traffic to a spoofed endpoint. Trusted CAs/issuers must come from **approved configurations** with review and rotation processes.

## 14. Node.js mTLS Example: Authenticating Client Workloads

A server can require client certificates for workload-to-workload endpoints. The example below focuses on the **mTLS channel**; action/resource authorization must be added alongside it.

```ts
import https from "node:https";
import { readFileSync } from "node:fs";

const server = https.createServer(
  {
    key: readFileSync("/run/tls/server.key"),
    cert: readFileSync("/run/tls/server.crt"),
    ca: readFileSync("/run/tls/approved-client-ca.pem"),
    requestCert: true,
    rejectUnauthorized: true,
    minVersion: "TLSv1.2"
  },
  async (req, res) => {
    const tlsSocket = req.socket as import("node:tls").TLSSocket;
    if (!tlsSocket.authorized) {
      res.writeHead(403).end();
      return;
    }

    // mTLS proves the client holds a cert accepted by trust policy;
    // safely extract and verify workload identity (SAN, trust domain).
    // Never treat a valid cert as permission to call every API.
    res.writeHead(501, { "Content-Type": "text/plain" });
    res.end("Add verified workload authorization policy");
  }
);

server.listen(8443);
```

**Important warnings:**

- This example intentionally returns `501`; it is **not a complete business endpoint**. Before handling real requests, verify the **specific client identity** and map it to allowed operations and resource grants.
- `req.socket.authorized` or certificate signature verification **does not grant roles automatically**. Accept only workloads permitted by policy, not every client certificate under a shared CA.
- Server private keys must be protected on mount/read; prevent other workers or logs/debug paths from accessing them.
- When TLS terminates at a proxy, the application may **not** receive the client's TLS socket. Verify mTLS at the proxy and pass identity context to the backend over a protected, anti-spoofing channel.
- Production servers require proper error handling, graceful shutdown, health checks, key rotation, and middleware/rate limits.

### 14.1. An mTLS API Must Still Validate the Use Case

Suppose `preview-worker-prod` calls `GET /internal/documents/doc-91`. Even with a valid peer certificate, the service must check:

```text
peer workload identity == preview-worker-prod
AND operation == document.read-for-preview
AND job grant issuer + audience + subject are valid
AND tenantId/documentId match grant
AND grant is unexpired and unrevoked
AND document state permits preview
```

This combines **secure communication** with **complete mediation**: the channel protects data in flight; the data-owning service guards actions.

## 15. NGINX Example: Edge HTTPS and Upstream TLS

A reverse proxy can **terminate client TLS** and initiate a separate TLS connection to the backend. The conceptual NGINX example below requires the proxy to verify the upstream certificate against an approved CA.

```nginx
upstream documents_backend {
    server documents.prod.example.invalid:8443;
}

server {
    listen 443 ssl;
    server_name api.example.invalid;

    ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /documents/ {
        proxy_pass https://documents_backend;

        # Set expected Host at backend; never derive upstream certificate
        # verification target from client-supplied headers.
        proxy_set_header Host documents.prod.example.invalid;

        # Verify upstream peer certificate and hostname.
        proxy_ssl_server_name on;
        proxy_ssl_name documents.prod.example.invalid;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
        proxy_ssl_verify_depth 3;

        # Gateway must still strip/overwrite client-sent identity headers,
        # authenticate users, and enforce policies.
        proxy_set_header X-Verified-User "";
    }
}
```

**Read limitations carefully before use:**

- `ssl_protocols` indicates an illustrative compatibility range; the specific NGINX/OpenSSL version and current policy determine exact TLS 1.2/1.3 and cipher suite support.
- `proxy_ssl_verify on` and `proxy_ssl_name` are vital so the proxy **not only encrypts but also verifies the upstream endpoint**. Omitting them can leave backend HTTPS connections without expected identity validation.
- `proxy_ssl_trusted_certificate` is an approved CA file; manage its rotation and write permissions.
- This snippet omits full client AuthN/AuthZ, rate limits, timeouts, body sizes, error handling, and forwarded headers. **Never treat it as a complete production config.**
- Clearing `X-Verified-User` merely illustrates distrusting self-asserted headers; real systems must propagate verified identity consistently across authn middleware and all routes.
- `proxy_pass` establishes TLS from proxy to upstream; it **does not share a TLS session** with the browser.

### 15.1. Do Not Confuse Ingress TLS with Backend TLS

A Kubernetes Ingress `tls` block primarily defines TLS at the ingress endpoint. It **does not prove** the ingress controller uses HTTPS/mTLS to backend services; backend behavior depends on the specific controller and extra configuration.

```yaml
# Illustrates an Ingress with TLS at ingress; backend encryption requires
# separate controller/Gateway API configuration and testing.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: documents-public
  namespace: documents
spec:
  tls:
    - hosts:
        - api.example.invalid
      secretName: api-edge-tls
  rules:
    - host: api.example.invalid
      http:
        paths:
          - path: /documents
            pathType: Prefix
            backend:
              service:
                name: documents-api
                port:
                  number: 8443
```

**Port 8443 does not automatically tell Ingress to speak HTTPS to the backend.** Inspect your **actual controller's** configuration, enable proper TLS/mTLS features, and verify connections in tests. Never copy annotations between different controllers assuming identical semantics.

### 15.2. NetworkPolicy and TLS Do Two Different Jobs

Kubernetes `NetworkPolicy` restricts which pods can reach which ports, yet it cannot verify hostnames/certificates or require TLS for HTTP requests. Combine network policies with TLS/mTLS and AuthZ rather than substituting one layer for the others.

## 16. Certificates, Private Keys, and Trust Stores Are Security Assets

A secure TLS connection relies on **proper identity issuance and management**. Valid certificates issued to the wrong workload or stolen private keys still create severe risks.

### 16.1. Certificate Lifecycle

```mermaid
flowchart LR
    ID["Identify endpoint<br/>owner + SAN"]
    ISSUE["Issue certificate<br/>issuer/CA policy"]
    DEPLOY["Distribute cert/key<br/>least privilege"]
    VERIFY["Client verifies chain<br/>SAN + purpose"]
    RENEW["Renew / rotate<br/>on schedule"]
    REVOKE["Revoke / remove trust<br/>when needed"]
    AUDIT["Audit & reconcile<br/>actual state"]

    ID --> ISSUE
    ISSUE --> DEPLOY
    DEPLOY --> VERIFY
    VERIFY --> RENEW
    RENEW --> VERIFY
    VERIFY --> REVOKE
    ISSUE -.-> AUDIT
    REVOKE -.-> AUDIT
```

### 16.2. Issuance Conditions

- Who is permitted to request a cert for `admin.prod.example.invalid`?
- Are name ownership, workload service accounts, or trust domains validated?
- Which SANs, EKUs, and validity windows does the cert hold?
- Which CA/intermediate holds signing authority, and under what constraints?
- Who can retrieve private keys or request CA issuance on behalf of another service?
- Does actual **client verification** enforce hostname and trust policies?

If a staging workload can request a certificate under a production identity, mTLS will authenticate a **misissued identity**, and role mappings won't save the flawed trust assumption. Protect certificate issuance/attestation and trust anchors.

### 16.3. Private Keys Must Not Be Distributed Like Generic Configs

Never commit private keys to Git, bake them into container images, pass them through queues, logs/debug outputs, or place them in broad shared directories. Use managed secret delivery / PKI automation; restrict file/secret permissions and process access.

When hardware/KMS/HSM key protection is available, verify **whether key types and operations are genuinely non-exportable**. Never assume a key is non-exportable simply because a secret lives in "cloud KMS."

### 16.4. Rotation and Revocation Are Not Identical

- **Renewal / rotation:** Issuing a new cert/key and transitioning services cleanly; may require an approved overlap window.
- **Revocation:** Ensuring certificates/credentials are rejected when verifiers enforce matching mechanisms or trust policies.
- **Trust anchor removal:** Removing a CA/issuer or trust condition from verifiers; carries broad impact.

Never claim that because a "cert was revoked," all clients instantly reject it. Systems vary widely in CRL/OCSP behavior, or instead rely on short-lived certs, trust rotation, or control-plane checks. **Revocation latency and behavior when revocation sources are unavailable must be tested.**

### 16.5. Clocks, Expiry, and Certificate Automation

Monitor certificate expiration, clock synchronization, issuer availability, CA bundle deployments, and rollouts. An expired certificate can trigger major outages, pressuring operators to disable verification. Prevent this via:

1. Timely alerts for expiring certificates.
2. Auto-renewal with clear owners and access policies.
3. Safe reloading of certificates/keys/trust stores in running processes.
4. Compatibility tests for new keys/certs and rollback plans.
5. Negative tests proving expired or misidentified certs are still rejected.

### 16.6. Pinning and Independent Trust Anchors

Public-key/certificate pinning can reduce certain risks from broad trust stores in specific threat models, yet introduces risk of **locking clients out during key/cert rotation**. If pinning is used, maintain backup pins, update mechanisms, and incident response plans.

Pinning is not mandatory for every application merely because TLS is used; decide based on threat model, platform, and operational capability.

## 17. Choosing Enforcement Points: TLS Does Not Remove the Need for Authorization

TLS is vital when transmitting sensitive data, yet application services must still check:

- **Principal:** Which user or workload is authenticated?
- **Action:** Is the caller permitted to perform this operation?
- **Audience:** Is the token/grant intended for the receiving API?
- **Resource/tenant:** Do the document, payment, or job belong to the right scope?
- **State/time:** Is the permission still valid, and is the resource unlocked/undeleted?
- **Data minimization:** Return only needed fields rather than copying raw entities?
- **Audit:** Are decisions and outcomes logged without exposing credentials?

### 17.1. TLS Does Not Stop a Valid Client from Sending Unauthorized Commands

A viewer account connecting over HTTPS with a valid server certificate can still try `POST /admin/users/assign-role`. Without function-level authorization checks, secure transport will not prevent BFLA.

### 17.2. mTLS Does Not Replace Job Grants

A worker proving identity `export-worker-prod` via mTLS still needs a valid grant for `tenant-A/doc-91` before Data API returns data. A workload certificate never grants blanket read access to all documents.

### 17.3. Never Skip Input Validation Because "Traffic Is Encrypted"

TLS-protected payloads can still contain attacker-crafted input. Parsers must validate schemas, lengths, formats, injection controls, path traversal, SSRF, and business rules. TLS secures **the transport pipe**, not the trustworthiness of the payload.

### 17.4. Defending Against Confused Deputy

If a backend accepts an arbitrary URL and issues an HTTPS call carrying privileged provider tokens, it could send tokens to an attacker-controlled endpoint. Bind **destinations, redirects, hostname validation, outbound credential audiences, and purposes**; never forward `Authorization` headers when following redirects to different origins.

## 18. Protecting WebSocket, gRPC, and Other Protocols Over TLS

It is not only REST that needs encryption in transit. Every protocol has its own **upgrade points, termination boundaries, and identity handling**.

### 18.1. WebSocket

- `wss://` is WebSocket over TLS; `ws://` provides no TLS on that hop.
- Browsers may open a WebSocket from an HTTPS page, yet servers must still validate origin/session/token per threat model and **authorize individual messages/subscriptions**.
- If WebSocket upgrades at a proxy and forwards plaintext to the backend, evaluate and secure that inner hop.
- Messages can carry sensitive content, tokens, or metadata; never log raw frames unchecked for debugging.

A valid `wss` connection does not authorize a client to subscribe to `all-tenants-audit`. Channel security is distinct from data authorization.

### 18.2. gRPC

gRPC commonly runs over HTTP/2 and, in production deployments, is protected with TLS. Verify:

1. Clients verify proper server identity.
2. When using mTLS, services verify exact client workload identities.
3. Token-bearing metadata is never sent to wrong audiences/destinations.
4. Every RPC method/stream enforces AuthZ per operation and resource.
5. Behind proxies/sidecars, every gRPC hop has an explicit TLS policy.
6. Long-lived streams handle credential renewal, token expiry/revocation, and authorization changes per contract.

An mTLS-secured gRPC channel does not make `AdminService.DeleteAll` permissible for everyone.

### 18.3. Webhooks and Callbacks

An HTTPS webhook receiver must still verify **sender authenticity and event integrity** using provider mechanisms (such as signatures/MACs and replay windows where supported). Any client on the Internet can send HTTPS requests to a public endpoint.

Conversely, services sending outbound callbacks/webhooks must validate **authorized destinations**, never using a user-supplied URL to exfiltrate provider tokens or PII.

### 18.4. Remote Administration

SSH or VPN/IPsec are channel-protection mechanisms distinct from TLS with their own properties. This lesson focuses on TLS given its prevalence in HTTP/APIs, yet general principles remain identical:

- Verify peer/host keys and trust anchors properly.
- Never use plaintext protocols when channel confidentiality is required.
- Manage credentials, rotation, and access logs.
- Never equate establishing a connection with administrative authorization.

## 19. Logging and Observability: TLS Does Not Protect Logs Post-Decryption

A system with every network hop encrypted can still leak data if the Gateway logs `Authorization` headers and full request bodies to APM. **At TLS termination and application processing points, payloads are plaintext inside process memory.**

### 19.1. Log and Telemetry Checklist

| Location | Data Potentially Held Post-TLS Termination | Controls |
| --- | --- | --- |
| CDN / API Gateway | URLs, queries, cookies, headers, request/response bodies | Logging allowlists, retention, access controls |
| Service mesh proxy | HTTP metadata, peer identities, errors, configured payloads | Restrict tracing; never capture secrets |
| Application logger | Business objects, user attributes, exceptions | Safe log schemas, source redaction |
| APM / trace | Headers, URIs, parameters, exception details | Filter data before export |
| DB query logging | SQL statements or literals carrying PII | Parameter binding, audit/log policies |
| DLQ / retry store | Message bodies and error objects | Minimal payloads, retention, and ACLs |
| Crash / core dumps | Memory holding tokens, plaintext, private keys | Restrict debugging, retention, OS permissions |
| Browser analytics | URLs, session identifiers, form values | Data collection policies and SDK configs |

### 19.2. Purposeful Request Logging

```json
{
  "event": "tls_peer_and_api_authorization",
  "requestId": "req-884",
  "peerWorkload": "export-worker-prod",
  "tlsEstablished": true,
  "action": "document:read-for-export",
  "tenantId": "tenant-A",
  "resourceId": "doc-91",
  "decision": "DENY",
  "reasonCode": "WRONG_JOB_SCOPE"
}
```

Never log certificate private keys, raw access tokens, session cookies, signed URLs, or full document bodies. Even log identifiers can be sensitive metadata requiring appropriate read access and retention.

### 19.3. TLS Telemetry Is Not Proof of Security

A `TLS_HANDSHAKE_SUCCESS` metric proves only that a connection succeeded under current configuration; it **does not prove** hostname validation is enabled, every hop uses TLS, or requests are resource-authorized.

Useful telemetry includes TLS version/cipher family metadata, certificate expiry, verification failures, plaintext HTTP request counts, direct-backend callers, peer identity mismatches, and policy denies—without collecting raw payloads.

### 19.4. Avoid Accidentally Logging Secrets in URLs

`GET /download?token=...` may function as a bearer capability, yet URLs can appear in access logs, browser history, or referrers depending on architecture. Where signed URLs are unavoidable, restrict TTLs, scopes, recipients, log retention, and link transmission; never equate HTTPS with immunity from endpoint URL leakage.

## 20. Failures, Downgrades, and Failing Securely

A system may behave properly on the happy path yet **open access when a certificate expires or a verifier fails**.

### 20.1. Failure Matrix

| Incident | Protective Response | Dangerous Anti-pattern |
| --- | --- | --- |
| Certificate expired | Connection fails; fix renewal/cert chain | Disable certificate verification |
| SAN / hostname mismatch | Client rejects endpoint | Trust CA and skip hostname check |
| Unknown CA / key | Reject or apply approved trust update | Trust arbitrary caller-supplied CAs |
| TLS handshake error | Bounded retries and outage handling | Fall back to HTTP |
| Server accepts only old TLS | Upgrade client/server or approve temporary exception | Re-enable weak protocols/ciphers indefinitely |
| Invalid mTLS client identity | Refuse sensitive API access | Accept because source IP is private |
| Proxy re-encryption failure | Never forward plaintext upstream unprotected | Disable TLS on internal hop |
| Certificate renewal outage | Alert and execute rollover runbook | Share one private key across all services |
| Job grant wrong audience | Resource API rejects despite valid TLS | Accept because "internal service" |
| DNS or route leads to wrong host | TLS identity validation rejects | Disable server-name verification |
| OCSP / CRL unavailable | Enforce approved revocation policy; document actual guarantees | Claim "revocation checked" when check didn't run |
| Policy Service timeout | Grant no new sensitive access without proof | `catch { allow(); }` |
| Mandatory audit fails | Fail secure or use durable fallback per policy | Report "audited" when write failed |

### 20.2. Never Use "Trust All Certificates"

Some dev environments use self-signed certificates, tempting developers to disable client verification. A better design:

1. Establish an owned test-environment CA.
2. Distribute the public CA certificate into a **dedicated dev/test trust store**, isolated from production.
3. Issue server certs with matching service SANs.
4. Enable peer verification and negative tests.
5. In production, use approved trust anchors and issuance policies.

### 20.3. No Silent Downgrades

A service might try HTTPS, hit an error, and fall back to `http://...`. For endpoints handling secrets, PII, or admin operations, that is an **unintended loss of channel protection**.

**HTTPS-only / TLS-required** must be enforced across clients, proxies, service ingress, and tests. Transient errors may be retried, yet **security requirements must never be stripped**.

### 20.4. Availability Policies Are Also Security

Fragile PKI automation can cause system-wide outages, pressuring operators to turn off mTLS. Protection requires operational resilience:

- Certificate expiry monitoring and automated renewal plans.
- Phased rollouts with controlled trust-bundle overlap.
- Redundant issuers/PKI aligned with the threat model.
- Rollback tests ensuring confirmed compromised credentials are never re-accepted.
- Runbooks for certificate mismatches, broken chains, and clock drift.

**Failing securely** does not mean halting public non-sensitive features; it means **never opening sensitive connections, permissions, or data when mandatory security checks remain unverified**.

## 21. Verifying with Tools: Configuration Differs from Runtime Behavior

Never stop at reading `ssl_enabled: true`. Verify **clients, proxies, and servers**, including negative tests.

### 21.1. TLS Server Verification Examples

These commands are templates for **environments/resources you are authorized to test**. Addresses and CAs are illustrative; never probe arbitrary real endpoints from this lesson.

```sh
# Inspect HTTPS connection, certificate, and redirect chain.
curl -v --cacert ./approved-ca.pem \
  https://api.example.invalid/health

# Inspect certificate chain and hostname with OpenSSL s_client.
openssl s_client \
  -connect api.example.invalid:443 \
  -servername api.example.invalid \
  -verify_hostname api.example.invalid \
  -verify_return_error \
  -CAfile ./approved-ca.pem
```

Notes:

- `-servername` sets SNI; **it does not perform hostname verification by itself**. `-verify_hostname` combined with an appropriate trust CA expresses hostname checking.
- `-verify_return_error` causes verification failures to fail the command rather than merely printing warnings in certain tool invocations.
- Succeeding externally verifies only the hop contacted by the tool; backend/DB/broker hops still require separate tests.
- Never use `curl -k` or `--insecure` to conclude a channel is verified.
- Exact behavior depends on OpenSSL/libcurl versions, trust stores, proxies, and configs. Confirm commands match your target environment and certificate profile.

### 21.2. Mandatory Negative Tests

Prove that **a certificate issued for the wrong host is rejected**, not merely that "a valid certificate connects."

Test every configuration against:

- Cert signed by an untrusted CA.
- Cert from a valid CA but wrong SAN/hostname.
- Expired or not-yet-valid cert.
- Cert with improper EKU/key usage for the profile.
- Client lacking a cert on an mTLS-required endpoint.
- Client holding a valid cert but **wrong workload identity**.
- Unintended plaintext HTTP listener on backend.
- Client/proxy disabling TLS verification in any environment.
- Token/grant with wrong audience despite valid TLS/mTLS.
- Connecting to the right proxy where proxy→backend uses unauthorized plaintext.

### 21.3. Never Put Real Credentials in Command Lines or Logs

Command lines, shell histories, CI outputs, and debug artifacts can capture tokens, passwords, and private keys. When testing TLS, use public CA certs and test endpoints; **never print private keys**, and avoid using real production user tokens unnecessarily.

### 21.4. Verifying Actual Paths Across Every Hop

| Hop | Appropriate Evidence |
| --- | --- |
| Browser → Edge | HTTPS certificate/hostname checks, browser behavior, HSTS where used |
| Edge → Backend | Upstream proxy TLS config, controlled handshake logs, negative hostname tests |
| Backend → DB | Driver TLS config, server enforcement, verified peer, wrong-CA tests |
| Service → Broker | Broker listener policies, client TLS verification, broker ACLs |
| Mesh workload → workload | Strict mTLS enforcement, workload identities, authorization tests |
| Service → Provider | HTTPS peer validation, destination allowlists, redirect/token handling |
| Backup replication | Hop-by-hop channel protection and restricted principal/restore permissions |

A metric stating "100% of public requests use HTTPS" is **insufficient** if secrets traverse internal hops omitted by reporting tools.

## 22. Comprehensive Test Matrix for Data in Transit

### 22.1. Negative Tests

| # | Test Condition | Requirement | Expected Result |
| --- | --- | --- | --- |
| 1 | Browser sends HTTP to sensitive API | HTTPS-only | Credentials/data are not processed over HTTP |
| 2 | Client connects to server cert with wrong hostname | Identity verification | TLS failure |
| 3 | Server cert signed by untrusted CA | Trust anchor | TLS failure |
| 4 | Expired certificate | Validity | TLS failure |
| 5 | Server cert has improper usage/EKU | Certificate policy | TLS failure |
| 6 | Client configures `rejectUnauthorized=false` | Secure config gate | Rejected by CI/config lint |
| 7 | Backend TLS proxy configured for plaintext | Hop coverage | Detected by tests/inspection |
| 8 | Client omits cert on mTLS endpoint | Client AuthN | Blocked from protected API |
| 9 | Valid client cert carrying staging identity | Identity policy | Rejected by production |
| 10 | Valid workload identity, wrong-tenant job grant | App AuthZ | Denied by Data API |
| 11 | Access token valid issuer, wrong audience | Token profile | Denied by Resource API |
| 12 | Token sent across cross-origin redirect | Credential egress | `Authorization` not forwarded |
| 13 | Plaintext WebSocket `ws://` to private endpoint | Transport policy | Rejected |
| 14 | Plaintext gRPC to TLS-required service | Transport policy | Rejected |
| 15 | DB driver uses mode skipping hostname verification | DB TLS policy | Test/gate fails |
| 16 | Broker exposes TLS listener alongside plaintext consumer | Transport enforcement | Consumer rejected or detected by test |
| 17 | Metadata/certificate keys written to logs | Data leakage prevention | Caught by logging contract tests |
| 18 | JWKS/PKI fails; system falls back to HTTP | Fail secure | No downgrade |
| 19 | TLS 1.3 early data replays a mutation | Anti-replay | Operation not duplicated outside policy |
| 20 | Proxy terminates TLS yet trusts client `X-User-Id` | Trust boundary | Cannot spoof user |
| 21 | Attacker-selected HTTPS provider URL | Destination policy | PII/tokens not sent |
| 22 | TLS cert rotation leaves legacy trust bundle accepted forever | Trust lifecycle | Old identities/keys rejected per policy |
| 23 | Certificate checks enforced only at Gateway | Complete hop coverage | Audit flags weak inner hop |
| 24 | Private endpoint accessed by unauthorized IAM role | Resource AuthZ | Cannot read objects/secrets |

### 22.2. Positive Tests

1. Browsers and API clients with valid trust stores connect via HTTPS to the right hostname and receive authorized responses.
2. Gateway re-encrypts to backend using proper CA/hostname trust; valid requests succeed.
3. Workload A with valid mTLS identity and valid grant calls Data API and reads authorized resources.
4. DB driver with certificate validation reads/writes per DB role without disabling TLS.
5. Authorized broker producers/consumers connect over TLS/mTLS and process events respecting ACLs/idempotency.
6. Certificate renewal completes smoothly without dropping peer verification or enabling plaintext fallback.
7. Approved provider with TLS and minimal payload accepts valid requests; callbacks authenticate per protocol.
8. Clients lacking TLS 1.3 support yet permitted modern TLS 1.2 under policy operate when compatibility is approved.

### 22.3. Mutation Tests to Verify Your Test Suite Catches Bugs

In an authorized sandbox, temporarily introduce each change one at a time:

1. Remove `proxy_ssl_verify on` from the proxy.
2. Change `https://` to `http://` in an internal client.
3. Set `rejectUnauthorized: false` in an HTTPS client.
4. Swap expected SAN to an incorrect hostname.
5. Send a request without a client cert to an mTLS endpoint.
6. Have a service reuse an access token scoped for another API.
7. Enable raw `Authorization` header logging in a test proxy.
8. Remove duplicate protection on a mutation using early data/retries.

**Test/policy gates must catch every mutation.** Happy-path-only testing misses handshake, hostname, and bypass flaws.

Never run attack tests, scans, or certificate modifications against production outside authorized scope.

## 23. Risk-Based Design: Classify Connections Before Enabling TLS

Design decisions must clarify where TLS/mTLS is mandatory, where content-level encryption is also needed, and which paths lack any network transport requiring encryption.

### 23.1. Example Classification Table

| Data Flow | Data / Risk Points | Requirements to Evaluate |
| --- | --- | --- |
| Browser → Account API | Cookies, access tokens, user info | HTTPS server validation, HSTS where appropriate, cookie controls |
| Mobile app → Document API | Tokens, PII, file uploads | TLS server identity, network SDK trust, scopes and payload sizes |
| Gateway → Private Backend | Tokens, JSON bodies, user context | TLS/mTLS per boundary, upstream verify, identity propagation |
| Preview Worker → Data API | Documents, job grants | mTLS/workload identity, resource grants, egress limits |
| Documents API → DB | Customer records, DB credentials | DB TLS server verification, narrow DB IAM/roles, no plaintext fallback |
| Service → Redis | Session/cache values | TLS, ACLs, cache scope/retention |
| Service → Broker | Events/job context | TLS/ACLs and minimal payloads |
| Broker → Analytics sink | Sensitive datasets | Connector TLS, schema policies, sink access controls |
| Admin → Management API | Privileges to alter IAM/roles, certs | Encrypted channel + strong auth, SoD, audit |
| CI/CD → Deployment Platform | Token federation, artifacts | TLS server identity, token audience, role scope, provenance |
| Backup → Remote Storage | Database snapshots | Protected channel, encryption at rest, restricted restore permissions |
| Service → External Provider | Email, payment, integration data | HTTPS peer validation, destination allowlist, data minimization |

Protection levels must not depend solely on "public vs. private," but on **who processes plaintext, which credentials cross the wire, compromise likelihood, asset scope, and leakage impact**.

### 23.2. More Concrete Than "TLS Everywhere"

"TLS everywhere" is a helpful direction, yet reviewers need to know:

1. Which **hostname/identity** does each service hold, and how do verifiers validate it?
2. Which environments use private CAs/trust stores? Are staging and production separated?
3. Does proxy termination introduce any unapproved plaintext hops?
4. Do client drivers and broker connectors actually enable and verify TLS?
5. What data flows to logs/traces after decryption?
6. Which workloads can request keys/certs or alter policies?
7. If PKI/Key Service fails, does any fallback open access?
8. Which negative tests prove wrong identity, missing TLS, and wrong audience are blocked?

### 23.3. In-Process Calls Are Evaluated Differently

Function calls inside the same process are not network channels needing TLS, yet plaintext in memory still requires **scoping, encapsulation, isolation, and authorization logic**. Never "wrap TLS" around in-process calls merely to satisfy a checklist; prioritize accurate boundaries and threat models.

## 24. Migration: From Plaintext/Internal Trust to Verified Channels

Many legacy systems run internal HTTP or DB connections without hostname verification. Moving to TLS/mTLS requires careful planning to avoid outages while **never introducing weaker fallbacks**.

### 24.1. Roadmap

**Step 1 — Inventory traffic:** Catalog all client→edge, edge→service, service→DB/cache/broker, inter-node replication, worker→provider, CI/backup/admin flows. Classify payloads, owners, credentials, and current encryption status.

**Step 2 — Map termination points:** Who decrypts? Where does plaintext travel? Which proxies/sidecars can log bodies/headers? Identify bypass paths.

**Step 3 — Define trust policy:** Select CAs/issuers and certificate SANs/workload identities per environment; set TLS versions/ciphers based on policy and platform capabilities.

**Step 4 — Prepare issuance/rotation:** Issue/rotate certs with least privilege, manage trust bundles, configure expiry alerts, and test renewals.

**Step 5 — Configure both clients and servers:** Do not merely "turn on an HTTPS listener"; clients must verify CA/hostname, and servers must reject plaintext at mandatory boundaries.

**Step 6 — Migrate hop by hop:** Measurement phases can identify clients needing upgrades; for sensitive data, never leave "TLS optional" running indefinitely.

**Step 7 — Layer AuthN/AuthZ:** Map mTLS identities or audience-scoped tokens to operation/resource permissions. Never migrate to TLS and skip business checks.

**Step 8 — Verify end-to-end:** Use real identities and drivers to test no-TLS, wrong CA, wrong SAN, missing client cert, wrong audience, revoked grants, and positive paths.

**Step 9 — Close legacy ports/paths:** Remove plaintext listeners, disable `skip verify`, retire obsolete trust exceptions; inspect deployed configs afterward.

**Step 10 — Operate:** Monitor certificate expiry, trust drift, handshake failures, policy-change permissions, response/log contents, and downgrade incidents.

### 24.2. Transitional Periods Must Be Bounded

If a legacy consumer lacks modern TLS support, evaluate upgrading its SDK/runtime, deploying an approved adapter/proxy, or isolating its boundary. Every exception must document **owner, scope, data crossing, compensating controls, sunset date, and tests**.

Never silently "allow HTTP if HTTPS fails" to preserve availability. An IP allowlist does not replace peer validation; if forced temporarily by severe constraints, document the risk explicitly and track it as an exception.

### 24.3. Rollout and Rollback

When deploying new certificates/keys:

- Planned CA/cert overlap may be needed, yet never retain old trust anchors indefinitely.
- Roll out across client groups while watching handshake failures to catch dependencies.
- Roll back only to a compatible configuration **that still protects the channel**, never back to plaintext or trust-all.
- If a key is suspected compromised, never reuse it simply because the old config was convenient.
- Re-test both positive and negative flows after any topology, proxy, mesh, or driver change.

### 24.4. Certificate Lifetimes vs. Downtime

Short-lived certificates shrink abuse windows yet demand reliable automation. Long-lived certificates reduce renewal frequency yet expand compromise impact and are easily forgotten. **No single TTL fits every service**; choose based on risk and actual issuance/revocation capabilities.

## 25. Practice Exercise: Edge HTTPS with Unprotected Internal Hops

### 25.1. Current Architecture

A multi-tenant SaaS storing contracts and identity-document photos runs:

```text
Browser --HTTPS--> Public CDN
                        |
                      HTTPS
                        v
                   API Gateway
                        |
                        | HTTP
                        v
                   Documents API
                     |       \
                     |        \-- HTTP --> Search / OCR Service
                     |
                     +-- PostgreSQL (sslmode=prefer)
                     |
                     +-- Redis (plaintext)
                     |
                     +-- Broker (TLS listener + plaintext listener)
                                 |
                                 v
                            Export Worker
                                 |
                                 +-- HTTPS arbitrary URL --> Provider

Existing issues:
  1. Security report checked only browser → CDN HTTPS.
  2. Gateway → Documents API uses HTTP in a private subnet.
  3. A Node.js client calls an internal API with rejectUnauthorized=false.
  4. DB driver uses sslmode=prefer without hostname checking.
  5. Broker exposes both plaintext and TLS listeners simultaneously.
  6. Mesh enables mTLS, yet any valid service cert can call /admin.
  7. Worker uses a shared service account and token lacking clear audience.
  8. Browser sends signed download URLs in query/analytics logs.
  9. Debug proxy can capture full Authorization headers.
 10. A webhook receiver uses HTTPS only, skipping provider signature verification.
 11. CA/cert rotation is manual, with no expiry alerts.
 12. On handshake failure, an SDK retries automatically over HTTP.
 13. CI runners can read private keys and modify trust policies.
 14. Export Worker can open HTTPS to any host on port 443.
```

### 25.2. Tasks

1. **Create a data-flow and trust-boundary graph:** Mark every hop, TLS termination, plaintext zone, and potential logging point.
2. **Classify data:** Session tokens, PII, document bodies, signed URLs, job grants, and database credentials.
3. **Identify at least ten flaws:** Categorize into **transport**, **peer identity**, **authorization**, **data minimization**, and **operations**.
4. **Design Gateway→Backend:** Choose TLS/mTLS, SAN/workload identity, trusted CAs, and policy propagation without trusting client-sent forwarded headers.
5. **Design DB/broker/cache:** Specify server TLS enforcement and verified TLS clients; address plaintext listeners and roles/ACLs.
6. **Design Export Worker:** Separate workload identity, reduce scope, restrict egress to approved provider endpoints, and prevent SSRF.
7. **Design webhook receiver:** Explain why HTTPS alone fails to authenticate event senders; list signature/timestamp/replay checks per provider.
8. **Manage keys:** Define who issues certs, holds private keys, manages renewal/rotation/revocation, trust stores, and key-compromise response.
9. **Design logs:** Specify safe metadata to record and payloads/credentials to exclude.
10. **Test suite:** Write at least ten negative tests, five positive tests, and one CI gate catching `rejectUnauthorized=false`.
11. **Analyze blast radius:** If Preview/Export Worker suffers RCE, what does TLS still protect and how could worker privileges be abused?
12. **Write an ADR:** Document alternatives, latency/compatibility/operational tradeoffs, and acceptance criteria.

### 25.3. Reference Solution Outline

**Transport flaws:** HTTP between Gateway→Backend, plaintext Redis, optional DB TLS, and broker plaintext listener. **Peer-identity flaws:** `rejectUnauthorized=false`, DB skipping hostname verification, mesh trusting any CA workload. **Application flaws:** worker token lacking audience, unverified webhook signatures, `/admin` lacking operation-level AuthZ. **Sharing flaws:** signed URLs/tokens logged in `Authorization`/query logs. **Operational flaws:** unmonitored manual cert rotation, CI holding private-key/policy privileges, SDK HTTP fallback, arbitrary HTTPS egress.

**Target architecture:** Every sensitive network hop uses verified TLS; service-to-service uses workload identity where appropriate. Gateway strips client identity headers and backends verify source. Data API checks actor/job/tenant/resource, DB roles are narrowed, broker ACLs bind producers/consumers, and workers use short-lived grants. Egress permits only approved providers rather than arbitrary URLs; webhooks use TLS plus protocol-compliant message authentication.

**Testing:** Wrong SAN, wrong CA, expired cert, missing mTLS cert, staging identity, plaintext listener, wrong audience, wrong-resource job, cross-origin redirect, `Authorization` in logs, and HTTP failure fallback are all caught. Valid user, DB, broker, worker, cert-renewal, and provider flows continue working.

**Residual risks:** TLS terminates at authorized services, so those services see plaintext; RCE on a workload can still abuse permissions and data within that workload's scope. Isolation, least privilege, data minimization, auditing, and independent revocation remain necessary. In-transit protection cannot recall already-downloaded files or already-logged secrets.

## 26. Sample Architecture Decision Record

```text
ADR-107: Protecting Data in Transit Across All Trust Boundaries

Context:
- Platform handles multi-tenant documents, credentials, PII, and events.
- HTTPS was previously verified only at public edge; several backend/DB/broker
  hops may run plaintext or skip server identity checks.
- Workloads in private networks still face RCE/lateral-movement risks.
- TLS termination, mesh, cloud endpoints, and provider traffic require
  clear policies and runtime verification evidence.

Decision:
- Every network hop carrying sensitive data requires encrypted and
  integrity-protected channels per current policy, preferring modern TLS.
- Clients verify server trust chains, SAN/hostname, and key usage;
  never use trust-all or disable certificate validation.
- Allow TLS 1.3; allow TLS 1.2 only when needed and configured with
  approved ciphers/policies. No plaintext fallback.
- Document edge termination on data-flow diagrams; require backend
  re-encryption for protected hops.
- Apply mTLS or appropriate workload authentication at key trust
  boundaries; certificate identity does not grant business authorization.
- Resource services enforce function, tenant, job grant, and data scope
  independently of TLS and network location.
- DB/cache/broker clients verify TLS peers; servers reject plaintext
  where required; separate broker ACLs and DB roles.
- Authenticate webhook messages per protocol and enforce anti-replay
  where needed rather than relying solely on HTTPS.
- Restrict egress destinations, redirects, and credentials; TLS to an
  attacker-controlled host is never considered safe.
- Assign owners/automation, least privilege, alerts, and audits for
  private keys, CA issuance, trust bundles, and cert rotation.
- Gateways/proxies/meshes must not log raw Authorization, private keys,
  sensitive request bodies, or signed URLs outside approved policies.
- CI and runtime permission tests verify all hops, wrong identities,
  downgrades, side effects, certificate renewals, and drift.

Alternatives Not Chosen:
- Protecting only client → CDN with HTTPS.
- Treating private VPC/VPN or service mesh alone as sufficient guarantee.
- Enabling TLS while skipping hostname/certificate verification.
- Falling back to HTTP whenever PKI/handshake fails.
- Sharing one cert/private key and DB admin role across all services.

Tradeoffs:
- Adds cert automation, trust stores, and upstream TLS verification.
- Introduces handshake/CPU overhead and client/driver compatibility constraints.
- Requires managing CA/key rotation, outages, certificate lifecycles, and logs.
- Gateways/services still observe plaintext; do not claim E2EE.

Acceptance Criteria:
- Browser, edge, backend, DB, broker/cache, and egress are verified against
  the connection inventory with no unapproved plaintext hops.
- Wrong CA, wrong SAN, expired certificates, and untrusted client
  identities are rejected at every required boundary.
- No rejectUnauthorized=false or HTTP downgrades exist.
- DB/broker clients use connection modes enforcing full server verification.
- Every API still checks actor/workload, token audience, action, tenant,
  and resource; mTLS never acts as an admin role.
- Rotation causes no fail-open; cert expiry triggers alerts.
- Webhooks, mutations, replays, and redirects are tested separately.
- Logs/traces contain no raw credentials/PII outside policy.
- Actual deployment configs and permission tests are reconciled.

Residual Risks:
- Authorized plaintext-handling endpoints/proxies can still be compromised.
- Network metadata and traffic patterns remain observable.
- Exported or logged/stored data needs protection beyond TLS.
- Issuer/PKI/Identity/Key control planes are shared dependencies requiring
  role separation, hardening, and dedicated incident response.
```

## 27. Pre-Deployment Encryption-in-Transit Review Checklist

### 27.1. Data and Paths

- [ ] Sensitive data and credentials are identified across every product network flow.
- [ ] **All hops** are mapped: browser/mobile, CDN, gateway, ingress, service, worker, database, cache, broker, replicas, backups, and providers.
- [ ] **TLS termination / re-encryption / passthrough** points are marked, noting where proxies or backends see plaintext.
- [ ] Hop-by-hop TLS is never mislabeled as E2EE when intermediaries decrypt content.
- [ ] Each sensitive hop has encryption and integrity policies; exceptions have owners, rationale, and expiry dates.
- [ ] DNS/SNI/IP/traffic-size metadata is evaluated; TLS is never claimed to hide all metadata.
- [ ] Administrative, replication, telemetry, and backup transfer flows are included.

### 27.2. TLS and Certificate Validation

- [ ] HTTPS/TLS is enforced per policy with no silent downgrade to HTTP.
- [ ] TLS versions and cipher suites suit the environment; weak protocols are not kept indefinitely for compatibility.
- [ ] Clients verify **CA/trust anchors**, certificate paths, validity, identity/SAN, usage, and revocation policies.
- [ ] Server certificates match hostnames/trust domains; DNS or private IPs never substitute for verified identity.
- [ ] No `rejectUnauthorized: false`, `verify=False`, or `curl -k` is used as production config or verification.
- [ ] HTTPS clients never accept CAs, hostnames, redirect targets, or trust policies from untrusted input.
- [ ] HTTP/2, HTTP/3/QUIC, gRPC, and WebSocket enforce transport protection suited to protocol and topology.
- [ ] TLS 1.3 early data/0-RTT is disabled or protected against replay for non-idempotent mutations.
- [ ] Session resumption and ticket/PSK lifecycles are evaluated against risk.

### 27.3. Internal Communication

- [ ] Edge→backend enforces TLS/mTLS where boundaries require it, **not just client→edge**.
- [ ] Ingress controllers, load balancers, and service meshes are configured to **verify upstream**, not merely open port 443/8443.
- [ ] Backends never trust identity headers from unauthenticated clients or proxies.
- [ ] mTLS distinguishes workload identities by service, environment, and trust domain.
- [ ] A valid client cert under a shared CA does not automatically authorize all operations.
- [ ] Service owners check token audience, job/action, tenant/resource, and state at enforcement points.
- [ ] DB drivers enforce TLS server identity validation; both DB proxy and DB server hops are evaluated.
- [ ] Brokers, caches, and replication clients enforce TLS per policy with no leftover plaintext listeners.
- [ ] Broker ACLs, DB roles, object policies, and service permissions bound blast radius without shared admin credentials.

### 27.4. Keys and Operations

- [ ] CAs/issuers, SANs, trust stores, key ownership, and certificate issuance are governed per environment.
- [ ] Private keys never appear in Git source, image layers, logs, queues, or unnecessary shared directories.
- [ ] Permissions to use keys/certs are separated from permissions to alter the workload's CA/IAM/trust policies.
- [ ] Certificate expiry alerts, renewal automation, and safe trust-bundle update plans are in place.
- [ ] Revocation / trust removal is tested against real verifiers, with acceptable latency and clear failure policy.
- [ ] Certificate renewal or PKI failures never automatically disable TLS/mTLS verification.
- [ ] Rollback plans **never widen trust** or re-accept compromised keys.
- [ ] HSTS, HTTPS redirects, and `includeSubDomains`/preload (if used) are reviewed for compatibility and operational impact.

### 27.5. Data, Integrations, and Monitoring

- [ ] Gateways/proxies/APM/tracing never log raw tokens, cookies, signed URLs, secrets, or excess sensitive bodies.
- [ ] Signed URLs are treated as bearer capabilities with TTLs/scopes and kept out of URL logs beyond policy.
- [ ] Webhook receivers verify source/message signatures/timestamps/replay per provider protocol, not just HTTPS.
- [ ] Egress endpoints/redirects are constrained by provider and purpose; bearer tokens never leak cross-origin.
- [ ] Each provider receives only data required for the use case; HTTPS never proves sharing is authorized.
- [ ] Caches, queues, search, and workers process post-TLS data with AuthZ, retention, and data minimization.
- [ ] Network segmentation and private endpoints reduce reachability, **never replacing AuthN/AuthZ**.
- [ ] Audits/telemetry log identity, decisions, outcomes, certificate lifecycles, and drift without collecting secrets.

### 27.6. Evidence and Testing

- [ ] Positive tests cover verified client/server identities, TLS/mTLS/DB/broker, and cert rotation.
- [ ] Negative tests cover wrong CA, wrong SAN/hostname, expired cert, and missing/wrong client cert.
- [ ] Tests verify HTTP/plaintext listeners are rejected where policy mandates TLS.
- [ ] Tests verify tokens/grants with wrong audience/resource are rejected **even when TLS/mTLS succeeds**.
- [ ] Tests verify cross-origin redirects do not carry `Authorization` headers.
- [ ] Tests cover proxy→backend re-encryption and actual per-hop configuration.
- [ ] Tests verify job retries, 0-RTT, or related replay vectors do not duplicate side effects.
- [ ] Tests verify renewal/PKI failures never cause fail-open behavior.
- [ ] Mutation/config tests prove CI detects `skip cert verify`, downgrades, and secret logging.
- [ ] Tests run against real identity/trust policies in an authorized sandbox, not only mocked TLS helpers.
- [ ] ADRs record decisions, compatibility constraints, termination points, residual risks, and exception owners.

## 28. Self-Assessment Questions

1. How does data in transit differ from data at rest and data in use?
2. Does HTTPS between the browser and Gateway prove backend/DB traffic is also encrypted?
3. What guarantees does TLS provide regarding confidentiality, integrity, and peer authentication?
4. Why does TLS not prevent BOLA/BFLA or SQL injection?
5. Should a valid certificate chain whose SAN mismatches the hostname be accepted?
6. How does a root CA/trust anchor differ from a server's private key and public key?
7. Why are private IPs or VPNs insufficient to guarantee content confidentiality?
8. What general advantages does TLS 1.3 offer, and when might TLS 1.2 still be needed under policy?
9. Why is falling back from HTTPS to HTTP on handshake failure considered fail-open?
10. Why might TLS 1.3 0-RTT early data require application-layer replay protection?
11. Which risk does forward secrecy mitigate, and which plaintext copies does it not protect?
12. When a Gateway terminates TLS and re-encrypts to the backend, does the Gateway see plaintext? Should this be called E2EE?
13. How does mTLS differ from server-only TLS?
14. Why does mTLS proving `worker-prod` not prove permission to read all documents?
15. What trust flaw can arise from sharing one CA between staging and production?
16. Why does PostgreSQL/libpq `sslmode=verify-full` differ from merely preferring TLS?
17. If a broker has a TLS listener while a plaintext listener remains open, what risk persists?
18. Does a `tls` block in a Kubernetes Ingress automatically encrypt Ingress→Pod traffic?
19. Why must an NGINX proxy using `https://upstream` still check `proxy_ssl_verify` and hostname?
20. Can a service connecting over valid TLS to a user-chosen HTTPS endpoint still exfiltrate data?
21. Does an HTTPS webhook receiver know for certain the request came from the legitimate provider?
22. How do `wss://` and `ws://` differ? Does a TLS WebSocket connection authorize every message?
23. Does TLS conceal all IP addresses, timing, traffic sizes, DNS lookups, and SNI?
24. Which components can still see plaintext and log data even when the network uses TLS?
25. When a cert is compromised, how do rotation, revocation, and trust-anchor removal differ?
26. Why does marking a certificate "revoked" in a CA console not prove all clients immediately reject it?
27. Which risk does pinning mitigate, and what problem can it cause during rotation?
28. If a server runs TLS 1.3 only and a legacy client breaks, how do you evaluate compatibility without dropping protection?
29. Which negative test proves a client actually verifies hostnames rather than merely opening an encrypted channel?
30. How do you verify Gateway→Backend, Backend→DB, and Broker→Worker all meet policy, not just Client→Gateway?
31. Why is `curl -k` invalid as proof of successful certificate validation?
32. On an export worker suffering RCE, what does TLS still protect and which business permissions must still be restricted?
33. If a signed URL appears in access logs, does network TLS prevent the bearer capability from being read from logs?
34. How can CI or production detect if a new SDK introduces `rejectUnauthorized=false`?
35. When the PKI or Job Policy Service times out, what must hold true so failures never turn into access?
36. Which trust boundaries, exceptions, and test evidence must an encryption-in-transit ADR document?

**Key takeaway:** **Encryption in transit** protects information **traveling between peers verified under policy**; it does not protect plaintext after TLS terminates, nor does it grant business permissions. Identify every hop, verify CA/hostname/SAN properly, enforce required TLS channels instead of plaintext fallbacks, evaluate mTLS for workloads, govern keys/certificate lifecycles, and eliminate logging/bypass paths. Combine **least privilege, complete mediation, secure defaults, defense in depth, minimized data sharing, and runtime negative tests** so a system does not merely "have HTTPS," but genuinely protects data across trust boundaries.
