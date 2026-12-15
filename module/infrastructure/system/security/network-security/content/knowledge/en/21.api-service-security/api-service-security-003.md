# Service-to-Service Authentication in API and Network Service Security

**Service-to-service (S2S) authentication** is the process by which a service, workload, automated job, or server application **proves its identity** when connecting to another service. Unlike user login with passwords/MFA, S2S typically operates **without a human at a screen**: one API calling another API, a background job accessing a database through a gateway, microservices exchanging messages, or an on-prem system connecting to cloud services.

In the **SECURITY_NETWORK_SECURITY** module, connection security relies on more than IP addresses, VLANs, or VPNs. Layers such as **network segmentation, firewalls, TLS/PKI, NAC, IDS/IPS, traffic monitoring, and cloud infrastructure** restrict paths and reduce risk, yet when two applications actually exchange data, they still need to know: **who the calling service is, whether it possesses valid credentials, and exactly what actions it is permitted to perform**.

For example, an order-processing service may need to read inventory and create payment requests. If the entire internal network shares a single API key or an overly broad token granting access to every service, an attacker who compromises one workload can **move laterally**, call other APIs, or extract data beyond intended purpose. A sound S2S design must combine **verifiable machine identities, protected transport channels, least privilege, credential lifecycle management, and traceability**.

This lesson focuses on defensive principles and operations: **mTLS, workload certificates, OAuth 2.0 client credentials, JWT/opaque access tokens, token exchange, workload identity federation, SPIFFE/SPIRE, Kubernetes service accounts, service meshes, API gateways, monitoring, and testing**. Configurations and identifiers in this lesson are vendor-neutral illustrations; never deploy them directly to production without validating them against your products and policies.

## 1. Learning Objectives

After this lesson, learners should be able to:

1. Distinguish **user authentication**, **service authentication**, **device authentication**, **API authorization**, and **channel protection**.
2. Describe the trust boundaries of a **Service A → Service B → Service C** call and the identity data that must be preserved at each hop.
3. Explain options including **mTLS, OAuth 2.0 client credentials, signed JWT assertions, API keys, managed identities, and SPIFFE/SVID**.
4. Design workflows for **workload identity issuance, bootstrapping, credential issuance, rotation, revocation, and offboarding**.
5. Properly verify **certificate SAN/EKU/trust bundles** and **access token issuer, audience, signature, expiry, subject, and scopes**.
6. Identify risks of **token replay, secret leakage, confused deputy, header spoofing, token forwarding, overly broad scopes, and lateral movement**.
7. Understand S2S integration with **Kubernetes, service meshes, cloud workload federation, API gateways, VPNs, and network segmentation**.
8. Build **least-privilege policies**, observe multi-hop flows, and distinguish network/TLS/token/AuthZ failures.
9. Test both **permitted connections** and **access that must be denied**, including rotation and failover.
10. Maintain runbooks for token/key exposure, certificate expiration, identity provider outages, or misgranted permissions.

## 2. What Is Service-to-Service Authentication?

A distributed system typically comprises:

- **Client service:** the component actively initiating requests.
- **Resource service/API:** the component receiving requests and serving data or performing actions.
- **Identity/credential issuer:** CA, authorization server, workload identity provider, or trusted key-issuing system.
- **Policy decision/enforcement:** API service, gateway, service mesh proxy, or IAM making access decisions.
- **Security telemetry:** logs, traces, SIEM, and identity inventories.

S2S authentication answers **"Who is calling?"** via credentials or cryptographic proof. Authorization answers **"Is that caller allowed to invoke this specific API?"**

| Concept | Question | Example |
|---|---|---|
| **Workload identity** | Who is the workload recognized as by the organization? | `orders-api` in the `production` namespace |
| **Authentication (AuthN)** | How does the caller prove its identity? | mTLS certificate or OAuth client authentication |
| **Channel protection** | Is data protected in transit? | TLS 1.3 or IPsec per architecture |
| **Authorization (AuthZ)** | Can the caller invoke this resource/action? | `orders-api` may GET inventory but not DELETE |
| **User delegation** | Which user is the service calling on behalf of, with what rights? | Frontend API calls orders API under a user session |
| **Audit** | Who did what, where, when, under which policy? | Service identity, request ID, resource, outcome |

**Foundational mistake:** treating an API request originating from an internal IP or running on the same cluster as already authenticated. IPs, namespaces, and VLANs are merely network context; they can change with NAT, autoscaling, proxies, Pod restarts, or be abused if a node is compromised.

## 3. Reference Architecture: Three Services and Trust Boundaries

Suppose an application consists of:

- **`orders-api`:** receives order requests.
- **`inventory-api`:** provides stock status.
- **`payments-api`:** executes payment transactions.
- **Identity provider (IdP)/CA:** issues machine identities or credentials.
- **Gateway/service mesh:** controls connections, routes, mTLS, and policies as supported.

```mermaid
flowchart LR
    U["User / client"]
    G["Public API Gateway\nUser AuthN + Edge Policy"]
    O["orders-api\nWorkload Identity O"]
    I["inventory-api\nWorkload Identity I"]
    P["payments-api\nWorkload Identity P"]
    ID["IdP / Authorization Server\nCA / Workload Issuer"]
    SIEM["Logs + Traces / SIEM"]
    U -->|"User session/token"| G
    G -->|"Trusted identity context"| O
    O -->|"S2S credential + TLS\nGET inventory"| I
    O -->|"S2S credential + TLS\nCreate authorized payment"| P
    ID -. "Issue/rotate credentials" .-> O
    ID -. "Trust/JWKS/CA bundle" .-> I
    ID -. "Trust/JWKS/CA bundle" .-> P
    O -. "Audit" .-> SIEM
    I -. "Audit" .-> SIEM
    P -. "Audit" .-> SIEM
```

**Every arrow is a distinct authentication and authorization boundary.** Successful user authentication at the public gateway **does not prove** `orders-api` can call arbitrary endpoints on inventory or payments. Conversely, valid mTLS between `orders-api` and `payments-api` **does not prove** the customer agreed to pay that amount.

### 3.1. Where Are the Trust Boundaries?

1. **Internet → API gateway:** authenticates external users/clients and prevents abuse.
2. **Gateway → `orders-api`:** proves requests truly arrive from a trusted gateway; forwards user context securely.
3. **`orders-api` → `inventory-api`:** authenticates `orders-api`'s identity and limits stock-read rights.
4. **`orders-api` → `payments-api`:** authenticates caller, verifies operation permissions and business context.
5. **Workload → issuer:** ensures only eligible workloads can request credentials for their own identity.

**Do not grant transitive chain trust:** "the gateway authenticated the user so every downstream service trusts every request." Downstreams must evaluate **caller identity, user delegation if present, resource, and their own policy**.

## 4. Machine Identity Differs from User Identity

An S2S call may carry **two identities**:

- **Machine/service identity:** which application is executing the connection.
- **End-user identity:** which end user requested the action, if acting on a user's behalf.

Example: **`orders-api`** calls **`payments-api`** to pay for **`user-123`**'s order. `payments-api` needs to know:

- The caller is a validly deployed `orders-api`.
- `orders-api` is permitted to create payment requests.
- The action relates to an order belonging to `user-123` and is permitted by business rules.
- Data about `user-123` is not an arbitrary client-supplied header string.

### 4.1. Three Distinct Cases

| Flow | Identity Used for Decisions | Example |
|---|---|---|
| **Machine-only** | Service identity and app scope | `nightly-sync` job → inventory-read API |
| **On-behalf-of user** | Service identity **and** delegated user context | Web/API → downstream user profile |
| **Administrative automation** | Privileged workload identity, separate approval/policy | `deployment-controller` → infrastructure API |

An **OAuth client credentials** token typically describes the permissions of the **client application**, not an individual user. If an action depends on user rights, a separately designed and verified **delegation or token exchange** mechanism is needed.

## 5. Common S2S Authentication Models

| Model | Identity Proof | When Suitable | Limitations / Risks |
|---|---|---|---|
| **mTLS** | X.509 certificate + proof of private key | Internal, service mesh, B2B | PKI/trust lifecycle, cert identity mapping |
| **OAuth 2.0 client credentials** | Client authenticates to authorization server and receives access token | API-to-API, SaaS, cloud | Bearer tokens can be stolen; scope/audience must be exact |
| **JWT client assertion/`private_key_jwt`** | Client signs assertion with private key to authenticate to issuer | Confidential clients avoiding long-lived shared secrets | Key registration, assertion validation, replay protection |
| **Managed workload identity/federation** | Assertion from cloud/Kubernetes/workload platform trusted by issuer | Cloud/hybrid, CI/CD, Kubernetes | Overly broad trust policies or wrong audience/subject |
| **API key** | Secret string tied to caller or app | Legacy/simple, quotas & identification | Easily copied, shared keys, often overly broad permissions |
| **Static shared secret/HMAC request** | Shared key signs requests or challenges | Legacy/specialized with strict design | Key distribution, canonicalization, replay, clock skew |
| **SPIFFE/SVID** | Standardized workload identity with X.509-SVID/JWT-SVID | Multi-workload systems, meshes, platform identity | Requires attestation, trust bundles, resource AuthZ |
| **Network/IP allowlist** | Connection address or location | Supplemental firewall layer | **Insufficient as service AuthN** |

A system can combine **mTLS + OAuth tokens + network policies**. Layers do not replace one another: mTLS verifies the channel/peer; access tokens express **audience and scopes**; firewalls/NAC restrict connection origins.

## 6. Security Principle: Identity Must Be Issued to the Right Workload

S2S risk begins at step one: **who is allowed to request credentials for which identity?**

Typical identifiers:

- **Service account name:** `orders-api`.
- **Namespace/environment:** `production/orders`.
- **Cluster/region:** `prod-cluster-a`.
- **Workload instance:** specific Pod/VM/serverless task.
- **Owner/team:** `order-platform`.
- **Trust domain:** organizational domain issuing verifiable identities.

A workload in the **`dev`** namespace should never be able to change a token request name to receive a certificate or token for **`payments-prod`**.

### 6.1. Bootstrapping Trust Chain

```mermaid
flowchart TD
    Start["New workload starts"]
    Platform["Platform attests source\nnode/pod/VM/service account"]
    Issuer["Identity Issuer/CA/STS\nchecks attestation + policy"]
    Cred["Issue short-lived credential\nfor exact identity/audience"]
    Target["Target API\nverifies AuthN + AuthZ"]
    Audit["Audit and rotation"]
    Start --> Platform --> Issuer
    Issuer -->|"PASS"| Cred --> Target --> Audit
    Issuer -->|"FAIL"| Reject["Deny credential issuance"]
```

**Bootstrapping is the trust anchor** of the architecture. If an attacker can attach a privileged service account to an arbitrary workload, subsequent certificates/tokens may be cryptographically valid yet **wrongfully owned**.

### 6.2. Minimum Requirements

- Workload identity ties to an approved **asset/deployment/service account**.
- The issuer uses appropriate **attestation or platform verification**, never trusting arbitrary client claims.
- Credentials carry appropriate **lifetime, audience, namespace/tenant, and permissions**.
- Keys are stored appropriately for the workload lifecycle, preferably never copied across workloads.
- Issuance/rotation/revocation logs and an accountable owner exist.
- When a workload retires, no new credentials are issued; active credentials are handled per policy.

## 7. Mutual TLS (mTLS): Both Sides Authenticate via Certificates

**TLS** protects connections; standard server-auth TLS lets clients verify the **server certificate**. **Mutual TLS (mTLS)** adds **server verification of the client's certificate**.

In an internal flow:

1. `orders-api` connects to `inventory-api` using the designated target hostname/identity.
2. `orders-api` verifies `inventory-api`'s **server certificate**: chain, SAN, validity, purpose, and trust policy.
3. `inventory-api` requests and verifies `orders-api`'s **client certificate** per mTLS policy.
4. Both sides prove possession of the corresponding private key during the handshake.
5. Post-handshake, `inventory-api` maps the **client identity** to API allow/deny policies.
6. Data requests flow over the protected channel and log the verified identity.

```mermaid
sequenceDiagram
    participant O as orders-api Client
    participant I as inventory-api Server
    participant CA as Trusted PKI / Identity Source
    CA-->>O: Client cert/key + trust bundle
    CA-->>I: Server cert/key + trust bundle
    O->>I: TLS ClientHello
    I-->>O: TLS ServerHello + server Certificate
    I-->>O: CertificateRequest (mTLS)
    Note over O: Verify inventory identity/chain
    O->>I: Client Certificate + proof
    Note over I: Verify orders identity/chain
    O->>I: Finished / protected request
    I->>I: Resource authorization
    I-->>O: Allowed response or deny
```

The diagram omits key schedule, `CertificateVerify`, `Finished` on both sides, and TLS 1.3 details. In practice, separate TLS sessions occur when traversing sidecars/gateways.

### 7.1. A Trusted CA Alone Is Not Enough

An internal CA can issue thousands of certificates across services. `inventory-api` must not merely check **"certificate signed by company CA"** and permit every API.

Check against:

- **Expected service identity** in the SAN, usually DNS or URI as appropriate.
- **Issuing CA/trust domain** permitted for that identity type.
- **EKU** such as `clientAuth`/`serverAuth` when used and required by policy.
- **Key usage, validity, and revocation/short-lived cert policy**.
- **Namespace/environment/tenant**, preventing dev from using production certs.
- **Authorized actions**: `orders-api` may only GET certain routes, never automatically exercise admin rights.

### 7.2. Client Certificates Differ from User Certificates

An mTLS client cert identifies a **workload**, not an end user. If a client cert identifies `orders-api`, the API must not assume every request originates from a specific user. Separate verified user context is needed if business logic depends on the user.

### 7.3. Certificate Expiration and Key Rotation

Workloads are often short-lived, so mTLS requires **automatic issuance, renewal/rekeying, trust bundle rotation, and alerts**. A compromised certificate or decommissioned service must follow lifecycle handling; never rely solely on eventual expiration if risk demands rapid response.

## 8. OAuth 2.0 Client Credentials: Applications Requesting Access Tokens

The OAuth 2.0 **client credentials grant** lets an eligible client obtain an access token to access resources it is authorized to reach itself. This is a common S2S model for **confidential clients**.

Basic flow:

```mermaid
sequenceDiagram
    participant A as orders-api OAuth Client
    participant AS as Authorization Server
    participant B as inventory-api Resource Server
    A->>AS: Authenticated token request, grant_type=client_credentials
    AS->>AS: Authenticate client + evaluate policy/scopes
    AS-->>A: Access token + expires_in + token_type
    A->>B: HTTPS request + Authorization Bearer token
    B->>B: Validate token, audience, issuer, scope + resource policy
    B-->>A: Authorized response or deny
```

**The authorization server** must authenticate the client. Passing `client_id` alone in the request is not proof of identity; authentication may use a **client secret, mTLS client authentication, or signed client assertion** depending on product capabilities.

### 8.1. Illustrative Token Request

```http
POST /oauth2/token HTTP/1.1
Host: auth.corp.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <REDACTED-CLIENT-AUTHENTICATION>

grant_type=client_credentials&scope=inventory.read
```

This is a **protocol structure illustration**, not a live request to send. In the example, client authentication is configured with the authorization server and all connections must traverse **identity-verified TLS**. Never put client secrets into URLs, logs, source code, or public documentation.

### 8.2. Returned Access Token

```json
{
  "access_token": "<REDACTED-ACCESS-TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "inventory.read"
}
```

Actual token responses depend on the issuer. Using **`expires_in = 900` seconds** in the example is purely illustrative, not a mandatory standard lifetime.

### 8.3. Access Tokens Are Not Always JWTs

An **access token** can be:

- An **opaque token**: the API/resource server looks up status via a supported mechanism such as introspection.
- A **self-contained signed token**, commonly formatted as JWT/JWS.
- An issuer/resource-server-specific format.

**Do not try to decode every token as a JWT.** The API must know the issuer and validation profile it supports. If the issuer mints opaque tokens, seeing an unreadable string does not mean the token is malformed.

### 8.4. Machine-Only Grants Differ from User Delegation

Client credentials generally represent an **application/workload**. If `orders-api` calls `inventory-api` on behalf of a restricted user, using a broad machine token while relying on an unverified user header can cause **confused deputy** vulnerabilities. See the user delegation/token exchange model below.

## 9. Access Token Validation: Valid Signature Is Not Enough

When an API receives a signed JWT access token, it must **verify the entire security context**, not just decode the payload or check the signature.

Illustrative claim set:

```json
{
  "iss": "https://auth.corp.example.net/",
  "sub": "service-account:orders-api",
  "aud": "https://inventory.corp.example.net/",
  "exp": 1790000900,
  "nbf": 1790000000,
  "iat": 1790000000,
  "jti": "example-session-token-id",
  "scope": "inventory.read",
  "client_id": "orders-api"
}
```

Values are **sample data** without a real signature. A Base64URL-readable JWT payload **does not mean the token is verified**. Non-registered claim names vary by issuer profile.

### 9.1. Checks at the Resource Server

| Check | Must Verify | Consequence If Skipped |
|---|---|---|
| **Signature/MAC** | Exact key/algorithm pinned in policy | Anyone can forge payloads |
| **Allowed algorithm** | Accept only profile-permitted algorithms, never arbitrary token values | Algorithm confusion/accepting invalid tokens |
| **Issuer (`iss`)** | Exact issuer in trust configuration | Tokens from foreign tenants/IdPs accepted |
| **Audience (`aud`)** | Token issued **for this API** | Tokens for Service A replayed against Service B |
| **Expiration (`exp`)** | Token unexpired per policy | Old tokens remain valid indefinitely |
| **Not before (`nbf`)/issued at (`iat`)** | Token valid at current time; bounded clock skew | Tokens accepted outside intended window |
| **Subject/client identity** | Expected machine identity per profile | Caller does not match approved asset |
| **Scope/roles/permissions** | Authorized for route/action/resource | Valid token performs unauthorized actions |
| **Tenant/environment** | No prod/dev or customer/tenant mixing | Cross-trust-domain access |
| **Token type/profile** | Correct access token type accepted by resource server | Confusing ID token for access token |
| **Replay policy** | Where needed, enforce `jti`/nonce/sender constraint | Copied tokens replayed |
| **Key lifecycle** | Key still trusted per issuer/JWKS policy | Compromised/revoked keys trusted too long |

**Signature verification does not replace audience and authorization checks.** A valid access token for **`payments-api`** does not mean `inventory-api` may accept it.

### 9.2. JWT Headers Are Untrusted Input

In JWT/JWS, headers can contain **`alg`, `kid`, `typ`**, and other fields. These are external inputs and must be validated against policy.

Specifically:

- Never accept **`alg=none`** or disallowed algorithms for profiles requiring signatures.
- Never use **`kid`** as a file path, SQL fragment, or arbitrary URL.
- Never fetch keys from an arbitrary **`jku`/`x5u` URL** specified inside the token without a closed trust policy.
- Distinguish symmetric **`HS256`** keys from public **`RS256`/`ES256`** keys to prevent algorithm/key confusion.
- If libraries support multiple token profiles, **pin token type/issuer/audience** per endpoint.

A parser may decode JSON successfully without **performing cryptographic verification**; never treat decode as verify.

## 10. JWKS, Key Rotation, and Issuer Trust

An authorization server minting JWTs typically publishes public signing keys via **JWKS (JSON Web Key Set)** at a configured endpoint. The resource server fetches/caches keys from the **trusted issuer** to verify signatures.

```mermaid
flowchart LR
    A["Authorization Server\nSigning Key"]
    JWKS["Trusted JWKS Endpoint\nPublic Keys"]
    API["Resource Server\nJWT Validator"]
    R["Incoming JWT\nkid + signature + claims"]
    A -->|"Publish public keys"| JWKS
    JWKS -->|"Pinned issuer/JWKS config\ncache + rotation"| API
    R --> API
    API -->|"Validate and authorize"| D["Protected resource"]
```

Key constraints:

1. **JWKS URLs must come from trusted config/issuer metadata**, never directly from client requests.
2. Fetch JWKS over **TLS with proper certificate validation**.
3. Define clear cache **TTLs and fetch-failure behavior**.
4. During key rotation, maintain an **overlap** period so tokens signed with the old key do not trigger sudden outages, while retaining an emergency revocation path.
5. If a key is compromised, adding a new key while trusting the old key indefinitely is **insufficient**.
6. Never log entire tokens to debug key mismatches; log sanitized issuer, key ID, and error reason.

### 10.1. Opaque Tokens and Introspection

If an access token is opaque, the resource server can use **introspection** per issuer capabilities to check status/metadata. This adds network dependency and latency toward the authorization server or cache.

Policy must specify: **whether introspection is cached, cache TTL, when revocations take effect, and behavior if the introspection endpoint is unavailable**. There is no universal rule that "opaque tokens are always revoked instantaneously"; enforcement depends on caching and architecture.

## 11. Sender-Constrained Tokens: Reducing Stolen Bearer Risk

A **bearer token** allows anyone holding it to use it **within the scopes, lifetime, and conditions accepted by the resource server**. TLS protects transit, yet tokens can still leak via logs, memory dumps, debug endpoints, or a compromised workload.

Mitigations include:

- **Narrow permissions and short lifetimes**, tightly scoped audience.
- Protecting tokens at rest, in memory, in transit, and in logs.
- **Sender-constrained access tokens** where issuer/resource server support them—binding tokens to mTLS certificates or proof-of-possession keys.
- Enforcing authorization by service identity, resource, and action—not merely checking token validity.

### 11.1. mTLS Certificate-Bound Access Tokens

Some OAuth profiles allow access tokens to be bound to a **client mTLS certificate**. The resource server must verify **both the token and the client certificate** plus the binding linkage (e.g., `cnf` metadata per profile).

Merely seeing a "token is bound" claim without checking the actual TLS channel and certificate provides **no protection against token theft**.

### 11.2. DPoP and Other Proof-of-Possession Mechanisms

**DPoP** provides HTTP request-level proof of key possession in supporting OAuth implementations; it imposes rules on signatures, method/URL binding, freshness, and replay protection per profile.

DPoP **does not automatically replace mTLS**, and not all services support it. Whether using mTLS-bound tokens or DPoP, you must still verify **issuer, audience, scope, token expiry, and resource authorization**.

### 11.3. Replay and Clock Skew

To prevent replay in protocols/requests requiring uniqueness, context-specific **nonces, `jti`, timestamps, idempotency keys, and replay caches** may be needed. Adding a `jti` claim **does not block replay by itself** unless the resource server tracks/enforces it over an appropriate window.

Keep clock skew bounded; overly generous skew lets expired or not-yet-valid tokens be accepted longer than intended.

## 12. Signed Client Assertions and `private_key_jwt`

Instead of sending a long-lived client secret to the token endpoint, a client can prove possession of a private key via a **signed client assertion** when supported by the authorization server.

Concept:

1. The client is registered with a trusted **public key/certificate** at the authorization server.
2. When requesting a token, the client creates an assertion signed by its private key.
3. The authorization server verifies signature, client identity, intended audience, and timing/unique ID per profile.
4. If valid and permitted by policy, the server issues an access token for the requested resource.

Benefit: reduces distributing static shared secrets across many places, supporting clean rotation when managed properly.

Limitations:

- The private key still must be protected.
- Assertions must carry the **exact token endpoint audience**, reasonable lifetimes, replay defenses, and client binding.
- Never accept a **self-signed JWT assertion** directly as an access token unless the resource server/issuer agreed on a dedicated verification profile.
- Key registration/JWKS is also a critical trust boundary.

**Client authentication at the token endpoint** and **access-token validation at the resource server** are two distinct steps that may use different key sets and identities.

## 13. API Keys and Shared Secrets: Where Are They Still Seen?

Some internal or third-party APIs use **API keys** as credentials. Keys can be easy to deploy, but often carry drawbacks:

- If shared across multiple services, it is hard to identify which workload called.
- Without expiry/rotation, exposure damage persists indefinitely.
- If placed in URL query strings, keys leak into browser history, logs, or referrers.
- If overly privileged, one compromised caller can invoke every API.
- They lack cryptographic proof-of-possession of a private key unlike certificate-based identity.

### 13.1. When Required

- Each **client/workload gets its own key** with a clear owner.
- Grant only **least privilege and appropriate quotas**.
- Transmit over TLS; never log raw keys.
- Store in a **secret manager/keystore** or appropriate secret store—never hardcode in repos or images.
- Support independent **rotation and revocation** per client.
- Apply **network restrictions** where meaningful, without treating IP allowlists as a credential substitute.
- Define statuses for missing, expired, and revoked keys, and alert on anomalous usage.

If using **HMAC request signing**, specify canonical request formats, timestamps, nonces, key IDs, and replay protection. Never invent ad-hoc schemes with arbitrary string concatenation or accept signatures not bound to method/path/body/authority.

## 14. SPIFFE/SPIRE: A Standardized Workload Identity Model

**SPIFFE (Secure Production Identity Framework For Everyone)** defines a workload identity model formatted as URIs such as:

```text
spiffe://corp.example/ns/orders/sa/orders-api
spiffe://corp.example/ns/inventory/sa/inventory-api
```

These are example **SPIFFE IDs**, not DNS hostnames requiring resolution. The trust domain in the URI indicates the issuing system's trust domain—it does not grant permissions on its own.

**SPIRE** is an implementation of SPIFFE workload identity issuance and validation, providing:

- **Node attestation:** verifies nodes/agents per policy.
- **Workload attestation:** identifies which identity a running workload belongs to.
- **X.509-SVID/JWT-SVID:** identity documents and proofs usable for mTLS or supporting mechanisms.
- **Trust bundles:** root trust material for workloads to verify peers.
- **Workload API:** interface through which authorized workloads obtain credentials/trust material.

### 14.1. SPIFFE Identity Is Not Access Permission

If Service A holds a valid SPIFFE ID, Service B still needs policies answering:

- Which endpoints can A call?
- Which trust domain/namespace does A belong to?
- Which tenant/resource is the request targeting?
- Are special privileges or user delegation required?

**Flawed attestation → valid certificates signed for the wrong workload.** Therefore protect selectors, service accounts, node identities, trust bundles, and SPIFFE ID registration permissions.

### 14.2. Federation Between Trust Domains

When two clusters/partners operate separate trust domains, federation does not mean **trusting every identity from the other side**. Define bundles, peer scopes, identity patterns, authorization rules, and trust revocation mechanisms if the relationship ends.

## 15. Service Mesh: Automatic mTLS Requires Understanding Enforcement Points

A service mesh can facilitate mTLS between workloads via **sidecar proxies, node-level proxies, or ambient architectures** depending on the product. Workloads sometimes never handle certificates or mTLS handshakes directly.

```mermaid
flowchart LR
    A["Service A app"]
    PA["Mesh proxy A\nWorkload identity A"]
    PB["Mesh proxy B\nWorkload identity B"]
    B["Service B app"]
    CP["Mesh control plane\nCertificate + Policy"]
    A -->|"local app traffic"| PA
    PA <-->|"mTLS + authorization policy"| PB
    PB -->|"local app traffic"| B
    CP -. "identity / config" .-> PA
    CP -. "identity / config" .-> PB
```

### 15.1. Risks to Check

- Can traffic **bypass the proxy/mesh** via alternate ports, `hostNetwork`, nodes, paths, or service discovery?
- Is **mTLS mode** strict across all protected namespaces/ports, or merely "permissive"?
- Is service identity mapped accurately from workload/namespace/service account?
- If the mesh authenticates clients at the proxy, over what **trusted channel** does the backend app receive identity?
- When proxies crash or the control plane disconnects, does traffic **fail-open** outside policy?
- Are trust bundle/cert rotations monitored and rollback-ready?
- Does application AuthZ still enforce **resource-level checks**?

### 15.2. Mesh mTLS Differs from End-to-End App Authentication

A mesh may protect proxy-to-proxy hops, while the application sees a **local plaintext** connection or proxy header. If local hops allow bypasses or the app trusts user identity headers from any source, end-to-end security weakens.

Define specifically **where mTLS terminates, who can assert identity, and how the backend verifies identity**, rather than merely noting "mesh mTLS enabled."

## 16. Kubernetes ServiceAccounts and Projected Tokens

In Kubernetes, workloads can be assigned a **ServiceAccount**. Depending on configuration, Pods can receive **bound/projected service account tokens** with scoped audiences and lifetimes; these tokens reflect Kubernetes workload identity for authorized purposes.

Key points:

- A **ServiceAccount** is a cluster workload identity, **not a real human user credential**.
- Tokens meant for the **Kubernetes API** or another service should be scoped to **specific audiences** and matching trust policies.
- Never send Kubernetes tokens to arbitrary SaaS/APIs without a designed **federation/trust integration**.
- For workloads needing multiple audiences, manage each token/credential per scope.
- Restrict ServiceAccount and Kubernetes RBAC rights; default accounts should not hold broad permissions.

### 16.1. Deployment Intent Example

```yaml
# Intent model, NOT a directly applicable Kubernetes manifest.
workload:
  cluster: prod-cluster
  namespace: orders
  service_account: orders-api
identity:
  token_source: projected-service-account-token
  expected_audience: sts.corp.example.net
  lifetime: short-lived
  federated_issuer: "https://issuer.prod-cluster.example.net/"
permissions:
  allowed_cloud_role: inventory-reader
  deny_direct_admin_roles: true
controls:
  automount_unused_tokens: false
  restrict_secret_reads: true
  use_network_policy: true
  log_token_issuance_without_token_body: true
```

These fields describe policy intent, not valid Kubernetes YAML schema. In real manifests, verify **`serviceAccountName`, projected volumes/`TokenRequest`, `audience`, `expirationSeconds`, RBAC, and admission controls** per Kubernetes version and platform.

### 16.2. Common Pitfalls

- Sharing one ServiceAccount across **multiple services with different privilege levels**.
- Workloads having permission to modify Deployments/Pods and attach **privileged ServiceAccounts**.
- Tokens lacking audience restrictions or having excessively long lifetimes.
- Mounted tokens getting logged or sent to untrusted endpoints.
- Container images or CI/CD storing build-time Kubernetes tokens.
- Workloads able to read Secrets in other namespaces due to overly broad RBAC.
- Issuers trusting an entire cluster/namespace without pinning **specific subjects/service accounts**.

## 17. Cloud Workload Identity Federation and STS

Clouds provide mechanisms such as **managed identities, instance/service identities, workload identity federation, and Security Token Services (STS)**. The common goal is letting workloads **obtain short-lived credentials via platform identity**, reducing the need to store static access keys in files.

Cluster-to-cloud federation flow:

```mermaid
sequenceDiagram
    participant W as Workload
    participant K as Platform Identity Issuer
    participant STS as Cloud STS / Identity Federation
    participant API as Cloud Resource API
    W->>K: Request projected/bound identity assertion
    K-->>W: Assertion for designated audience
    W->>STS: Exchange assertion for credential per policy
    STS->>STS: Verify issuer, signature, subject, aud, trust mapping
    STS-->>W: Short-lived cloud credential
    W->>API: Request with cloud credential + TLS
    API->>API: IAM/resource authorization
    API-->>W: Response or deny
```

### 17.1. Federation Trust Policy Is Paramount

A privileged cloud role must never trust "any token from cluster X." Bind trust to **issuer + audience + subject/service account + namespace + environment/tenant**, adding further conditions where supported.

Risks frequently originate from **overly broad trust policies**, not necessarily invalid token signatures.

### 17.2. Cloud Metadata Services Are Not Free Secrets

Some VMs obtain credentials via an **instance metadata service**. Workloads vulnerable to SSRF or code execution may try to leverage the VM's metadata access.

Defenses:

- Least-privilege IAM roles; separate workloads by trust domain.
- Enable platform metadata protections such as token/session mechanisms, hop/TTL limits, and endpoint restrictions where supported.
- Apply proper egress/network controls; ensure public proxies cannot reach metadata.
- Never copy metadata credentials into logs or artifacts.
- Monitor credential usage from unusual locations/callers.

## 18. Token Exchange and Calling Downstreams on Behalf of Users

In user-facing applications, a **`Gateway → Service A → Service B`** call raises the question: **which token should Service B trust?**

Two unsafe approaches:

1. Forwarding the raw **user token** issued for the public gateway to every backend, even though backends are not in its audience.
2. Using an **admin machine token** to call every backend while passing user IDs via unverified headers.

### 18.1. Purpose-Built Delegation Model

When needed, an issuer/token service can support **token exchange** so Service A requests a token scoped for Service B with permitted rights, carrying necessary **actor/delegation** context per profile.

```mermaid
flowchart LR
    USER["User token\nAudience: API Gateway"]
    A["Service A\nAuthenticated actor"]
    ISS["Trusted Token Service\nAuthorize delegation"]
    B["Service B\nAudience-specific token"]
    USER --> A
    A -->|"Subject/actor context + policy"| ISS
    ISS -->|"Delegated token\nB audience + narrow scopes"| A
    A -->|"Call with delegated token"| B
```

Not every system requires token exchange. Machine-only flows can use dedicated S2S tokens and pass application-verified business context. What matters is **separating the user, the calling service, and delegated permissions** without conflating identities.

### 18.2. Confused Deputy

**Confused deputy** occurs when a privileged component is tricked by a lesser-privileged party into performing actions outside permitted scope.

Example: `orders-api` is allowed to create payment requests, yet if any caller can supply an **arbitrary `user_id` and `amount`** and the service calls `payments-api` with its own privileges, it can be abused as a proxy.

Mitigations:

- Verify **user/session and ownership** of the order.
- Bind payment invocation rights to **order state**, limits, policy, and genuine user action.
- Use narrow **audiences/scopes**; never forward tokens indiscriminately.
- Audit both the **service actor** and the verified **user/context**.
- Prevent replay on side-effecting operations via **idempotency/transaction safeguards**.

## 19. Least Privilege per Resource and Action

**Successful authentication** should only be the first condition. A resource service must determine:

- Which service identity does the caller hold?
- Which environment/trust domain?
- Which endpoint/method is being called?
- Which resource ID/tenant/owner?
- Is appropriate user delegation or business approval present?
- Does the call violate quotas, rate limits, transaction states, or permissions?

### 19.1. Illustrative Permission Matrix

| Caller Identity | Resource API | Method/Action | Decision |
|---|---|---|---|
| **`orders-api/prod`** | `inventory-api` | `GET /stock/{sku}` | Controlled allow |
| **`orders-api/prod`** | `inventory-api` | `DELETE /stock/{sku}` | Deny |
| **`orders-api/dev`** | `inventory-api/prod` | `GET /stock/{sku}` | Deny |
| **`billing-worker/prod`** | `payments-api` | `POST /settlements` | Allow per role and business logic |
| **`analytics-api/prod`** | `payments-api` | `POST /settlements` | Deny |
| **unknown workload** | All sensitive APIs | Any | Deny |
| **`orders-api/prod`** | `payments-api` | `POST /charge` | Only when request is verified and business-authorized |

A good policy **never uses broad wildcard grants** simply because services share a team or namespace. Use role/resource-specific scopes and test critical endpoints.

### 19.2. Authorization Is More Than Scope Strings

A token with **`payments.write`** is insufficient to authorize any arbitrary payment. The resource server must still check **amount, tenant, account ownership, order state, idempotency, and limits** per business logic. That is the distinction between **coarse-grained gateway policy** and **fine-grained application authorization**.

## 20. API Gateway and Reverse Proxy: Where to Trust Identity?

In a typical architecture, the **API gateway** terminates public TLS, validates access tokens, and forwards requests to backends. Backends may see only the gateway's IP and appended headers.

Risk: the backend trusts headers like **`X-User-Id`, `X-Client-Id`, `X-Authenticated-Service`** sent from any source. A client or workload with direct access to the backend can **spoof those headers**.

### 20.1. Trust Boundaries for Identity Propagation

1. **Block direct ingress to backends** when design requires all requests to traverse the gateway.
2. Gateway **strips/overwrites** any untrusted client-sent identity headers.
3. The gateway–backend channel must be **authenticated**, typically via mTLS or controlled network + service identity.
4. Backends trust metadata only from **trusted gateway identities** and should verify independently where needed.
5. For sensitive user context, use **signed tokens/assertions with exact audience** or integrity-checked mechanisms rather than plaintext headers alone.
6. Distinguish the **authenticated service** (gateway) from the **end-user** authenticated by the gateway; do not collapse both into one field.

### 20.2. TLS Termination Creates Separate Channels

```mermaid
flowchart LR
    C["External client"]
    G["API Gateway\nTLS A termination"]
    M["Mesh proxy\nTLS B"]
    B["Backend service\nAuthZ"]
    C <-->|"TLS A"| G
    G <-->|"TLS B per policy"| M
    M -->|"Local / protected hop"| B
```

When TLS terminates at a gateway or mesh proxy, **the application may not directly see the original client certificate**. Know how identity is propagated and which source the application trusts. Never assume "ingress mTLS enabled" means the app receives exact end-user or calling-service identity.

## 21. Network Segmentation and Zero Trust: Complementary Layers, Not Replacements

**Zero Trust** promotes verifying identity and authorization on every request/context rather than implicitly trusting "internal network" connections.

Networking still requires:

- **Firewalls/network policies:** permit flows only between required services.
- **Namespace/tenant/VRF segmentation:** separate security boundaries.
- **Egress restrictions:** prevent workloads from calling the Internet or metadata outside policy.
- **mTLS/TLS:** protect channels and authenticate peers.
- **Access tokens/identities:** express permissions tailored to the target API.
- **Application authorization:** evaluate object/tenant/action rights.
- **Observability:** detect anomalous behavior, false denials, and credential abuse.

### 21.1. Do Not Open the Entire Network Just Because mTLS Exists

If a cluster allows every Pod TCP access to every service, a compromised workload can launch connection floods or probe poorly protected APIs. mTLS restricts unauthenticated peers, but does not stop all **DoS, misconfigurations, or API flaws**.

A strong architecture combines **deny-by-default network policies + explicit service allowlists + workload identities + service-specific AuthZ**. Each layer independently limits a class of failures.

## 22. Lifecycle of Keys, Certificates, and Tokens

S2S credentials include certificate private keys, OAuth client secrets, signing keys, projected tokens, access tokens, and API keys. They do not share the same lifecycle.

| Credential | Where Stored/Handled | What Must Be Managed |
|---|---|---|
| **mTLS private key** | Workload keystore/TPM/HSM/mesh agent | Ownership, rotation, revocation, access |
| **X.509 certificate** | Workload/proxy | SAN/EKU, trust bundle, `NotAfter`, chain |
| **OAuth client secret** | Secret manager | Scopes, expiry, rotation, leak response |
| **JWT signing private key** | Authorization server/HSM | Key IDs, JWKS publication, emergency revocation |
| **Access token** | Client memory/cache | Audience, TTL, secrecy, retry/revocation |
| **Kubernetes projected token** | Pod-bound volume/runtime | Audience, lifetime, workload permissions |
| **Cloud temporary credential** | Runtime credential provider | Role policy, expiry, refresh, usage monitoring |
| **SPIFFE SVID** | Workload API/agent | Attestation, trust bundle, short-lived renewal |

### 22.1. Rotation Must Avoid Outages and Indefinite Old-Key Trust

A standard process includes:

1. Issue the **new credential** for the exact identity.
2. Update issuers, trust bundles/JWKS, and relying parties within scope.
3. Test on a canary workload.
4. Roll out in waves, measuring AuthN/AuthZ success rates and latency.
5. Remove the old key/certificate per the overlap schedule.
6. Verify the **old credential is no longer accepted** after the approved cutover.
7. Retain audit evidence and rollback procedures.

If a private key **was compromised**, shorten or eliminate overlap based on risk. Issuing a new key while continuing to trust the compromised key indefinitely is not incident handling.

### 22.2. Difference Between Token Expiration and Immediate Revocation

Signed JWTs can be verified offline by APIs until expiration; disabling an account/secret at the IdP **does not always invalidate already-issued tokens immediately**. Options may include:

- Short token TTLs.
- Denylists/revocation mechanisms or introspection per policy.
- Key rotation during issuer-level compromise.
- Blocking the service identity via policy at the gateway/mesh/backend.
- Terminating active sessions/connections where appropriate.

Every option balances **availability, latency, and urgency**.

## 23. Secret Management and CI/CD

Common sources of S2S credential leaks:

- Committed source code repositories or config files.
- Docker image layers or build artifacts.
- CI/CD environment logs, diagnostic dumps, job outputs.
- Overly permissive Kubernetes Secrets reads or weak controls.
- Unredacted URL query strings/headers in logs.
- Crash dumps, tracing baggage, monitoring metadata.
- Credentials shared between staging and production.
- Operators pasting tokens into tickets, chat, or dashboards.

### 23.1. Operational Rules

1. Prefer **workload identity/temporary credentials** over static secrets when supported by the platform.
2. When secrets are needed, store them in a **secret manager** with restricted read permissions.
3. Separate **development/test/production** and individual service identities.
4. Never use **build-time credentials** as runtime credentials.
5. Run secret scanning in pipelines, without treating scanning as the sole defense.
6. On suspected leaks: **revoke/rotate + verify usage + inspect logs**, not just deleting the secret from the latest commit.
7. Maintain a credential inventory with owner, purpose, and rotation mechanism.

### 23.2. Pipeline Execution Privileges

CI/CD may need deployment rights, yet should not automatically hold **production database read access, arbitrary certificate issuance, or cloud-wide IAM admin rights**. Use federation so CI obtains short-lived credentials bound to **repo/branch/environment/workflow** where supported; policies must enforce exact matches on those conditions.

## 24. Async Messaging: Service-to-Service Is Not Just HTTP

S2S authentication also applies when services use **message brokers, event buses, queues, Kafka, or RPC**.

Example:

- Producer **`orders-api`** publishes order-created events.
- Consumer **`fulfillment-worker`** reads events and processes them.
- The broker authenticates producers/consumers via mTLS, SASL, or supported mechanisms.
- The broker enforces authorization per **topic/queue/action**.
- Events may carry user/tenant context requiring integrity/origin verification per trust boundary.

### 24.1. Two Identity Layers

1. **Connection identity:** which producer/consumer may publish/subscribe.
2. **Message/business identity:** which business action generated the event, and whether origin and schema are valid.

If the broker allows `orders-api` to publish to the `payments-admin` topic, a valid mTLS connection **does not make that action legitimate**. Broker ACLs and consumer applications must enforce roles/resources.

### 24.2. Replay, Retries, and Message Idempotency

Brokers can redeliver events on consumer restarts or lost acks. This is not necessarily a replay attack; systems must design appropriate **at-least-once/ordering/idempotency** semantics.

For sensitive events:

- Define **event ID, producer identity, timestamp, tenant/resource**.
- Never blindly trust user IDs asserted by untrusted producers.
- Enforce least privilege per topic and consumer group.
- Guard against duplicate business execution with full auditing.
- Avoid putting secrets in message payloads and event logs.

## 25. Secure S2S Pseudopolicy

Below is an **intent model** for `inventory-api`. It is not a config file for Envoy, Istio, Spring Security, Kubernetes, Keycloak, or a specific cloud provider.

```yaml
policy_id: INVENTORY-S2S-PROD
resource_service: inventory-api
environment: production
transport:
  require_tls: true
  require_authenticated_peer: true
identity:
  trusted_issuers:
    - "https://auth.corp.example.net/"
  trusted_mtls_domains:
    - "spiffe://corp.example"
  reject_dev_identities: true
token:
  accepted_type: access_token
  expected_audience: "https://inventory.corp.example.net/"
  accepted_algorithms: ["RS256", "ES256"] # example only; must match issuer
  max_clock_skew_seconds: 30
  reject_unsigned: true
authorization:
  rules:
    - caller: "spiffe://corp.example/ns/orders/sa/orders-api"
      method: GET
      route: "/v1/stock/*"
      required_permission: "inventory.read"
      decision: allow
    - caller: "*"
      route: "*"
      decision: deny
network:
  allow_only_approved_callers: true
  prohibit_direct_bypass_of_auth_gateway: true
lifecycle:
  rotate_identity_credentials: automated
  alert_on_failed_renewal: true
audit:
  log_identity_and_policy_decision: true
  redact_tokens_and_secrets: true
```

**Important note:** whether *both* mTLS identity and an access token are required, or just one, must be **explicitly defined**. An implementation mistakenly using **OR** instead of **AND** can open unintended access paths.

### 25.1. Policy Must Match Application Reality

If some workloads lack SPIFFE IDs and use OAuth tokens, never silently allow every identity. Declare separate profiles per caller, route, and audience, then test combinations of **token/no cert, cert/no token, wrong token, wrong cert**.

## 26. Resource Server Logic Pattern

The pseudocode below illustrates a secure processing order for an API receiving JWT access tokens—**not production code or custom cryptography**.

```text
function authorizeS2S(request, trustedTransportIdentity):
    if transportPolicyRequiresMTLS:
        require verifiedClientCertificate(trustedTransportIdentity)
        require expectedWorkloadIdentity(trustedTransportIdentity)

    token = getAuthorizationBearerToken(request)
    require token exists

    claims = jwtLibrary.verifySignatureAndClaims(
        token,
        trustedIssuerConfig,       # pin issuer/JWKS and algorithms
        expectedAudience,          # only the receiving API
        expiryAndClockPolicy,
        expectedAccessTokenProfile
    )
    require claims is valid

    caller = bindCallerIdentity(claims, trustedTransportIdentity)
    require caller is permitted by environment/tenant policy

    resource = resolveTargetResource(request)
    action = resolveAction(request.method, request.path)
    require authorizationEngine.allows(caller, action, resource)

    if request is user-delegated:
        require verifiedDelegationForUserAndResource(request, claims)

    auditMinimal(caller, action, resource, decision="allow")
    return processRequest()
```

Use **maintained TLS/JWT/PKIX libraries**; never write custom signature algorithms, JWT parsers, or nonce comparisons. Library checks do not cover all business policies; **`iss`/`aud`/role/tenant** enforcement must live in the proper layers.

### 26.1. Appropriate HTTP Statuses

- **401 Unauthorized:** typically used when a request lacks accepted authentication credentials per HTTP mechanisms; may include `WWW-Authenticate` per protocol.
- **403 Forbidden:** caller is identified or request understood, yet **unauthorized** for the resource/action.
- **429 Too Many Requests:** rate limit/quota, not an AuthN failure.
- **TLS handshake failure:** may occur **before HTTP** if the mTLS certificate is invalid.
- **502/503/504:** may indicate gateway/identity service/backend unavailability; does not necessarily mean a bad token.

Exact mappings depend on the OAuth bearer token profile, API gateway, and application; logs must distinguish **AuthN, AuthZ, policy, and availability failures**.

## 27. Read-Only Inspection Commands and Safe Request Examples

Examples below are strictly for **services, certificates, and identities you are authorized to test**. Never place real production tokens in documentation or shareable output.

### 27.1. Inspecting a Server TLS Certificate

```bash
# Verify server certificate and hostname to an authorized endpoint
openssl s_client \
  -connect inventory.corp.example.net:443 \
  -servername inventory.corp.example.net \
  -verify_hostname inventory.corp.example.net \
  -verify_return_error
```

With private PKIs, clients may need to configure an **organization-approved CAfile/trust bundle**. Never use options that skip certificate verification to treat a connection as security-passing.

### 27.2. Inspecting a Workload's Public Certificate

```bash
# Read certificate metadata (DO NOT print private keys)
openssl x509 -in workload-cert.pem -noout -text
openssl x509 -in workload-cert.pem -noout -dates -issuer -subject
openssl x509 -in workload-cert.pem -noout -fingerprint -sha256
```

Verify **SAN (DNS/URI), EKU, issuer, validity, trust chain**, and policy mappings. A certificate fingerprint identifies a certificate—it does not prove API calling rights.

### 27.3. Example HTTPS API Call Over mTLS in a Lab

```bash
# Paths to authorized workload certificate/key;
# NEVER print or paste private keys into logs/chat.
curl --cert client-cert.pem \
  --key client-key.pem \
  --cacert trusted-ca-bundle.pem \
  -I https://inventory.corp.example.net/health
```

**`curl -I`** sends an HTTP HEAD request, which the application might not support. A 405 response is not necessarily an mTLS error. Private key files must have strict filesystem permissions; avoid passing passphrases in command-line history.

### 27.4. Observing Responses and Isolating HTTP Errors

```bash
# Never pass real tokens directly on the CLI to avoid leaking into history/process lists.
# Test only endpoints not requiring real credentials in an authorized lab.
curl -I -v https://inventory.corp.example.net/health
```

If an endpoint requires a token, use a **platform-approved token delivery mechanism** and commands designed not to log tokens. Avoid enabling verbose proxy/API logging that writes full `Authorization` headers.

### 27.5. Inspecting Kubernetes Metadata Within Authorized Scope

```bash
# Read-only inspection of ServiceAccount and Pods in an administered namespace
kubectl -n orders get serviceaccount orders-api -o yaml
kubectl -n orders get pods -o wide

# Check current Kubernetes identity permissions via RBAC API
kubectl auth can-i get secrets -n orders
```

Metadata read commands do not prove a projected token is accepted by a cloud STS; verify **issuer/audience/subject/trust policy** at the proper point. **Never print Secret contents or service account tokens** as monitoring evidence.

## 28. Logging and Observing S2S Across Multiple Hops

A request may traverse **`gateway → mesh → service → queue → downstream`**. To investigate AuthN/AuthZ, correlate by request/trace and identity at every hop.

| Field | Why Needed | Avoid Doing |
|---|---|---|
| **timestamp + timezone** | Align token expiry, rotation, and request timelines | Ignoring clock skew |
| **request_id / trace_id** | Link hops for the same transaction | Trusting unvalidated client trace IDs |
| **source workload identity** | Who initiated the connection | Relying solely on source IP |
| **destination service/resource** | Which API received the request | Logging only a generic hostname |
| **token issuer/audience** | Does the token belong to the right trust domain/API? | Logging full access tokens |
| **sanitized token identifier** | Supports correlation/revocation when policy allows | Logging raw secrets or bearer credentials |
| **mTLS peer SAN/URI/trust domain** | Analyze certificate and mapping | Logging private keys or session keys |
| **AuthN result** | Were credentials valid? | Mixing with AuthZ 403s |
| **AuthZ decision + policy ID** | Why allow/deny? | Omitting reason/rule |
| **route/response status** | Which hop emitted 401/403/5xx? | Assuming every error is a bad token |
| **identity/key rotation version** | Misalignment after rollout? | Relying on raw key material |
| **latency/retry count** | Is IdP/JWKS/STS or backend overloaded? | Retrying infinitely |
| **tenant/actor/delegation** | Acting for a user and right tenant? | Passing unverified user IDs |

### 28.1. Illustrative Event Log

```json
{
  "event_time": "2026-11-28T08:30:00Z",
  "trace_id": "trace-demo-001",
  "source_identity": "spiffe://corp.example/ns/orders/sa/orders-api",
  "destination_service": "inventory-api",
  "method": "GET",
  "resource_pattern": "/v1/stock/{sku}",
  "token_issuer": "https://auth.corp.example.net/",
  "token_audience": "https://inventory.corp.example.net/",
  "mtls_peer_validated": true,
  "token_signature_validated": true,
  "authorization_policy": "inventory-read-prod-v2",
  "decision": "allow",
  "response_status": 200,
  "credential_values_logged": false
}
```

This is an **example schema**. In practice, never log raw tokens, PII, or sensitive resource IDs unnecessarily; protect logs with **RBAC, retention, and auditing**.

### 28.2. Key Metrics

- S2S authentication success/error rates by caller, issuer, and target.
- Certificate expiry/renewal failures and trust bundle age.
- JWKS cache/refresh failures, unknown key IDs, token validation latency.
- Token issuer/audience mismatches, expired tokens, and clock skew.
- Authorization deny rates by policy/endpoint/tenant.
- Retry rates, 429/5xx, upstream timeouts, and service dependency latency.
- Workload identity issuance anomalies or unusual cloud role assumptions.
- Direct bypass traffic outside gateway/mesh via flow logs and network policies.

**Monitoring denied request counts alone is insufficient**; verify whether legitimate callers still meet SLOs and whether policies falsely block traffic after rotations.

## 29. Diagnosing S2S: Is the Failure in Channel, Identity, or Permission?

```mermaid
flowchart TD
    START["Service A cannot call Service B"]
    NET{"DNS, route, TCP/QUIC\nand gateway reachable?"}
    TLS{"TLS/mTLS handshake\nright peer and cert?"}
    TOK{"Access token valid?\niss, aud, signature, exp"}
    AUTHZ{"Caller allowed for\nresource/action?"}
    APP{"App/dependency\nsucceeded?"}
    NFAIL["Check DNS, NetworkPolicy,\nACLs, routes, proxies, MTU"]
    TFAIL["CA/trust bundle, SAN, EKU,\ncert expiry, service identity"]
    KFAIL["Issuer/JWKS, token source,\naudience, TTL, STS"]
    AFAIL["Scope, tenant, role,\nuser delegation, policy"]
    PFAIL["App logs, DB, queue,\nretry/idempotency"]
    DONE["Verify allow/deny,\nSLO, and audit"]
    START --> NET
    NET -- No --> NFAIL --> DONE
    NET -- Yes --> TLS
    TLS -- No --> TFAIL --> DONE
    TLS -- Yes --> TOK
    TOK -- No --> KFAIL --> DONE
    TOK -- Yes --> AUTHZ
    AUTHZ -- No --> AFAIL --> DONE
    AUTHZ -- Yes --> APP
    APP -- No --> PFAIL --> DONE
    APP -- Yes --> DONE
```

### 29.1. Distinguishing Symptoms

| Symptom | Likelihood | Evidence to Gather |
|---|---|---|
| **Connection refused/timeout** | Endpoint, route, firewall, network policy | DNS, FIB, ACL hits, upstream proxy |
| **TLS `unknown_ca`** | Root/intermediate untrusted | Cert chain, trust store, mTLS logs |
| **TLS `certificate_unknown`** | Invalid cert identity/EKU/expiry/policy | SAN, EKU, `NotAfter`, CA trust |
| **`401 invalid_token`** | Missing token, wrong signature/issuer/audience, expired | OAuth bearer errors and validator logs |
| **`403 insufficient_scope`** | Valid credential lacking permission | Scopes/roles + API resource policy |
| **Dev calling prod denied** | Different environments/tenants | Service identity, trust domain, policy |
| **Fails only after key rotation** | Stale JWKS/trust bundle, issuer change | Key IDs, cache TTL, rollout timeline |
| **Fails on only one replica** | Credential mount/cert refresh/config drift | Pod/VM identity, file generation/version |
| **Valid token still denied by API** | Resource-level AuthZ/ownership | Caller, tenant, endpoint, business rule |
| **mTLS proxy passes but app logs anonymous** | Identity propagation lost or untrusted | Proxy-to-app trust, headers/tokens |
| **Errors during IdP/STS outage** | Issuance/refresh dependency | Cache, TTL, issuer health, fail policy |
| **Spikes of 429/5xx** | Quotas/retries/DoS/backend capacity | Metrics, upstream errors, token service load |

A **TLS handshake error** may produce no HTTP status; an **API authorization failure** may return HTTP 403 while both TLS and the token are valid.

## 30. Service Identity Incident Response Runbook

### Step 1 — Identify Incident and Scope

- Which calling/target service, cluster/namespace, environment/tenant?
- Start time, commits/deployments, and any recent identity/key/cert policy changes?
- Are there signs of leaked tokens/secrets/cert keys or a workload using credentials from an unexpected location?
- Are legitimate services disrupted, or is unauthorized access occurring?

### Step 2 — Collect Minimal Evidence

- AuthN/AuthZ logs by **trace ID, caller, resource, policy version**.
- TLS/mTLS peer SAN/issuer/certificate fingerprint and validity.
- Sanitized JWT issuer/audience/key ID, validation result, and token age.
- JWKS/trust bundle/config rollout, IdP/STS/CA availability.
- NetworkPolicy, firewall, gateway, routing, and DNS state.
- Cloud audit logs when credentials are used from anomalous environments.

**Never paste bearer tokens, client secrets, or private keys** into tickets for investigators.

### Step 3 — Containment

If the failure is **authorization**: verify policy and intended caller/service before editing. Never grant broad permissions just to clear 403s.

If **credential compromise** is suspected: invalidate/revoke the credential or caller policy, rotate keys, inspect active sessions/issued tokens, and restrict network paths. Whether revocation takes immediate effect depends on the credential type.

If **issuer/STS** failed: restore issuance/refresh paths using existing policies, inspect cache TTLs and health; never disable validation or accept self-signed untrusted tokens.

### Step 4 — Recovery and Verification

- Right caller, right cert/token → accesses permitted resources.
- Wrong caller/audience/expired token → denied.
- User delegation still enforces permissions/context where required.
- No **direct bypass** paths outside gateway/mesh.
- Replicas and cloud regions have consistent trust bundles/keys.
- SLO/latency/denied-request rates return to baseline.

### Step 5 — Post-Incident Review

Document root cause, blast radius, detection time, actions taken, owner, policy/issuer versions, and added controls. Update **rotation automation, negative tests, inventory, SOC alerts**, and offboarding workflows.

## 31. Five Typical Operational Cases

### 31.1. Case A — Valid Token with Wrong Audience

**Context:** `orders-api` requests an access token to call `inventory-api`, yet the token actually carries **`aud = payments-api`**. `inventory-api` returns 401.

**Mistake:** verifying only signature and issuer and accepting the token because the same IdP issued it.

**Diagnosis:** inspect validation results, the API's expected audience, token acquisition config, and authorization server policy—without printing raw tokens.

**Remediation:** configure `orders-api` to request the exact resource-specific token; keep audience validation enabled on `inventory-api`. Test both valid and mismatched tokens.

### 31.2. Case B — mTLS Passes Yet a Dev Service Calls Prod

**Context:** a client holds a valid cert signed by a shared CA, yet the caller is **`orders-api/dev`** calling `inventory-api/prod`.

**Cause:** the backend checked only that the CA was trusted without mapping **service identity/environment**.

**Remediation:** restrict allowed SAN/SPIFFE IDs, trust domains, and authorization by environment; separate CAs/identities if architecture requires. Verify dev services are denied despite valid certificates.

### 31.3. Case C — Gateway Authenticates, Yet Backend Suffers Header Spoofing

**Context:** the gateway adds a user ID header; the backend can also be reached directly by Pods in the cluster that send the same header themselves.

**Risk:** the backend trusts an authenticated user without verifying the request actually came from the trusted gateway or a signed assertion.

**Remediation:** NetworkPolicy blocking direct bypasses, gateway–backend mTLS, ingress header sanitization, integrity-protected tokens/contexts, and resource-level AuthZ checks.

### 31.4. Case D — JWKS Rotation Breaks Part of the Replicas

**Context:** the authorization server rotates signing keys. Some `inventory-api` replicas accept new tokens while others return 401 due to stale JWKS caches.

**Investigation:** compare key IDs, cache TTL/refresh behavior, issuer metadata, rollout timestamps, token expiry, and affected nodes.

**Remediation:** fix approved overlap/refresh policies, synchronize JWKS validation, and watch canaries. Never disable signature verification or accept arbitrary key IDs.

### 31.5. Case E — Cloud Workload Receives Overly Broad Privileges

**Context:** a job in the `staging` namespace obtains credentials for a production cloud role because the trust policy checks only the **issuer** without binding subject/audience.

**Risk:** cryptographically valid credentials issued **to the wrong workload**.

**Remediation:** narrow federation trust to approved service accounts/namespaces/clusters, review role permissions, audit credential usage, and rotate if exposure is evidenced. Test that staging cannot assume production roles.

## 32. S2S Test Matrix: Positive and Negative

| ID | Scope | Authorized Test Condition | Expected Result |
|---|---|---|---|
| **T01** | mTLS | Service A holds valid cert with right SAN/trust | Service B authenticates identity accurately |
| **T02** | mTLS | Client without cert on mTLS-required route | Handshake/ingress denied |
| **T03** | mTLS | Cert signed by trusted CA with wrong workload identity | Denied per identity policy |
| **T04** | mTLS | Expired certificate in lab | Peer rejected |
| **T05** | mTLS | Controlled trust bundle/cert rotation | Replicas maintain valid connections |
| **T06** | OAuth | Valid client credentials with narrow scope | Receives resource-scoped access token |
| **T07** | OAuth | Wrong client secret/cert/assertion | Token endpoint rejects |
| **T08** | JWT | Token with valid signature, issuer, audience, expiry, scope | API permits approved action |
| **T09** | JWT | Token with wrong audience | API rejects; does not forward indiscriminately |
| **T10** | JWT | Expired or not-yet-valid token | Rejected per clock policy |
| **T11** | JWT | Disallowed `alg` header or unsigned | Fails authentication |
| **T12** | JWT | ID token substituted for access token | Resource server rejects |
| **T13** | JWKS | Planned key rotation with overlap | Validation remains stable; old key expires on schedule |
| **T14** | Opaque token | Introspection `active=false` | API rejects |
| **T15** | AuthZ | `orders-api` GETs inventory | Allowed per role/resource |
| **T16** | AuthZ | `orders-api` DELETEs inventory | Denied despite valid AuthN |
| **T17** | Isolation | `dev` workload calls `prod` API | Denied per env/namespace/tenant |
| **T18** | Gateway | Client sends forged `X-Authenticated-Service` header | Spoofed header does not determine AuthN |
| **T19** | Segmentation | Workload calls backend directly bypassing gateway | Network/policy denies per design |
| **T20** | Delegation | Valid service token, yet user does not own resource | Denied per object-level AuthZ |
| **T21** | Replay | Replayed state-changing request in lab | No duplicate transaction outside policy |
| **T22** | Kubernetes | Pod uses unauthorized ServiceAccount | Does not receive privileged workload credentials |
| **T23** | Federation | Valid token issuer, wrong subject/audience | Cloud STS denies role assumption |
| **T24** | Messaging | Producer attempts publish to out-of-scope topic | Broker ACL denies |
| **T25** | Secrets | Credentials revoked/rotated in lab | Old credentials rejected after cutover |
| **T26** | HA | IdP/JWKS/CA simulated unavailable | Fail behavior matches policy; verification never skipped |
| **T27** | Observability | Successful and denied requests traced | Log correlation complete without credentials |
| **T28** | Load | Concurrent token refreshes within approved test bounds | No retry storm; SLO maintained |
| **T29** | Offboarding | Service identity retired | Cannot request credentials or call APIs |
| **T30** | Rollback | Policy change triggers synthetic error in lab | Approved config restored without opening bypasses |

**Tests must run in lab/staging or approved production scopes.** Never use another organization's tokens, attempt to hijack real service accounts, or send destructive traffic to prove policies.

## 33. Misconceptions to Avoid

| Misconception | Why Wrong | Correct Understanding |
|---|---|---|
| "Services in the same VPC/cluster need no AuthN" | Network location is not strong identity | mTLS/tokens/workload identity per trust boundary |
| "TLS means we know which service called" | Server-only TLS authenticates only the server | Need client identity/mTLS/tokens |
| "Once mTLS passes, every API is allowed" | AuthN is not AuthZ | Verify caller + resource/action |
| "Signed by internal CA is enough" | CA can sign certs for many services | Verify SAN/SPIFFE ID/trust domain |
| "Access tokens are always JWTs" | Opaque tokens and other formats exist | Follow issuer profile/introspection |
| "A decodable JWT is valid" | Decoding does not verify signatures | Use verifier and claim validation |
| "Valid signature means right audience" | Token may target a different API | Check `aud`/`iss`/type |
| "Any user token can be forwarded downstream" | Audiences/delegations differ | Use resource-specific tokens/exchange |
| "Client credentials carry user identity" | Usually machine identity | Separate user delegation |
| "API keys inside a private network are safe enough" | Keys can leak and be reused | Secret lifecycle + TLS + AuthZ |
| "`X-User-Id` header is proof" | Clients can supply headers themselves | Trust only verified gateways/assertions |
| "Workload identity federation needs no tight policy" | Right issuer with wrong subject is still dangerous | Pin issuer/`aud`/`sub`/namespace |
| "Default Kubernetes ServiceAccounts carry no risk" | RBAC/mounts and role bindings may be overly broad | Least privilege and token audiences |
| "A valid SPIFFE ID grants admin rights" | ID only identifies the workload | Separate service-to-resource policies |
| "Mesh mTLS is end-to-end app AuthZ" | Apps may sit behind proxies and trust wrong headers | Verify termination/bypass paths |
| "Tokens aren't sent publicly so they can't leak" | Logs, memory, CI artifacts still leak | Treat tokens as credentials |
| "JWTs revoke instantly when an account is disabled" | JWTs can stay valid until `exp` | Short TTLs, deny/revoke policies, session handling |
| "Setting `jti` automatically stops replay" | Must actually inspect and track `jti` | Replay cache/nonces/transaction safeguards |
| "Any JWKS URL inside a token is trustworthy" | Attacker-controlled key source | Pin issuer/JWKS configuration |
| "Immediate key rotation causes no impact" | Trust caches/rollouts have lag | Controlled overlap, emergency revocation |
| "API 403 means TLS broke" | TLS can be fine while AuthZ denies | Distinguish layers |
| "Gateway blocked it so backend needs no checks" | Bypasses, misroutes, or business logic | Enforce AuthZ at the resource service |
| "NetworkPolicy removes need for issuer audits" | Token/credential abuse can still occur | Defense in depth and logging |

## 34. Checklist for Building Secure S2S Authentication

- [ ] Inventory of calling services, target APIs, owners, environments, namespaces/tenants, and trust domains.
- [ ] Distinguish workload identity, end-user identity, and service actor/delegation.
- [ ] Never treat source IP, VPN connection, or internal network location as sole proof of AuthN.
- [ ] Each workload has its own identity; never share credentials across differently privileged services.
- [ ] Bootstrap/attestation verifies workloads are authorized to receive claimed identities.
- [ ] TLS server certificates check SAN/chain/expiry/trust; no trust-all configurations.
- [ ] mTLS client identities verified specifically, not just CA trust.
- [ ] Authorization checks resource/action, tenant, and business ownership.
- [ ] Client credentials request tokens scoped strictly to necessary **resource audience** and scopes.
- [ ] Token validation checks issuer, audience, expiry, signature, algorithm allowlist, and token type/profile.
- [ ] JWT keys/JWKS fetched from trusted configured issuers, never arbitrary client-supplied URLs.
- [ ] Opaque tokens use appropriate introspection/validation mechanisms.
- [ ] Bearer tokens protected; short TTLs and sender constraints preferred where supported.
- [ ] Flows carrying user context use clearly designed delegation/token exchange.
- [ ] Never trust identity headers from sources other than trusted gateways.
- [ ] Gateways and meshes enforce network policies against direct backend bypass.
- [ ] Service mesh protects intended ports/identities; no unauthorized plaintext fallbacks.
- [ ] Kubernetes ServiceAccounts have scoped RBAC, audiences, and token lifetimes.
- [ ] Cloud federation pins issuer + audience + subject/workload conditions as required.
- [ ] Secret managers/HSM/TPM/workload APIs protect keys; never log private secrets/tokens.
- [ ] Automated renewal/rotation, trust bundle/JWKS refresh, and canary rollouts in place.
- [ ] Approved revoke/rotate/block/recover procedures exist for compromised credentials.
- [ ] Dev/test/prod separate identities, roles, keys, and trust policies where needed.
- [ ] Broker/topic/queue authorization checked separately from connection authentication.
- [ ] API gateway WAF/rate limits and backend AuthZ cooperate without replacing secure coding.
- [ ] Minimal logs record source identity, destination, policy ID, and trace ID.
- [ ] Bearer tokens, client secrets, private keys, full assertions, and sensitive user data excluded from logs.
- [ ] Alerts configured for AuthN/AuthZ anomalies, expirations, JWKS/key rotations, and cloud role assumptions.
- [ ] Positive/negative tests run for wrong issuer/audience/scope/cert/tenant and direct bypass.
- [ ] HA plan exists for IdP/STS/CA/JWKS and defined behavior on dependency outages.
- [ ] Runbooks exist for token compromise, cert expiry, 401/403s, trust drift, and rotation.
- [ ] Service offboarding removes credential-issuance rights, active access, and stale policies.
- [ ] Exception policies track owner, expiry, audit, and removal steps.
- [ ] Tests run only against authorized assets/identities without disrupting live systems.

## 35. Summary

**Service-to-service authentication** protects **workload identity and permissions when one service calls another**. It differs from human user authentication, from simply having a TLS connection, and from co-locating machines on a network/VPN. Key technologies include **mTLS/X.509, OAuth 2.0 client credentials, access tokens, signature/claims validation, workload identity federation, SPIFFE/SPIRE, Kubernetes ServiceAccounts, and service meshes**.

A secure deployment does not stop at "valid token signature" or "CA-signed certificate." **Resource servers must verify the exact issuer/trust domain, audience, caller identity, expiry, resource/action, tenant, and user delegation when applicable.** Through API gateways or meshes, properly handle **TLS termination, identity propagation, trusted headers, and bypass paths**.

Within **SECURITY_NETWORK_SECURITY**, S2S authentication works best when combining **TLS/PKI + firewall/NetworkPolicy + segmentation + API gateway/WAF + IAM/AuthZ + DNS/routing security + multi-source monitoring**. Solution quality is measured by the ability to **issue identities to the right workloads, allow only the right services to perform the right actions, deny unauthorized services, rotate/revoke credentials safely, and justify every decision with verifiable evidence**.
