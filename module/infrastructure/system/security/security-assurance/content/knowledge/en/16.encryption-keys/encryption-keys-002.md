# Encryption in Transit – Designing, Verifying TLS/mTLS, and Security Evidence

## Learning Objectives

After this lesson, you will be able to:

- Explain which properties **encryption in transit** protects and distinguish it from encryption at rest, digital signatures, user authentication, and application authorization.
- Describe core **TLS** components, including server authentication, certificate chains, CA/trust stores, hostnames, session key handshakes, authenticated encryption, and key/certificate lifecycles.
- Distinguish **HTTPS, TLS for database/broker connections, and mTLS**; understand the implications of TLS termination at gateways, CDNs, service meshes, and per-hop boundaries.
- Design protection standards for **client → gateway → service → database/queue/object storage/vendor** flows, including internal connections, management paths, and disaster recovery.
- Recognize risks from **disabled certificate verification, wrong audience/hostname, weak protocols, plaintext fallback, leaked private keys, failed certificate rotation, bypass paths, and 0-RTT replay**.
- Write security requirements, organize **positive/negative tests**, verify runtime configurations, and build evidence packages following **risk → requirement → control → test → evidence → finding → remediation/retest**.
- Practice with Java 17, Spring Boot, JDBC, and continuous assessment planning within **SECURITY_SECURITY_ASSURANCE**.

## 1. Why Is Encryption in Transit Needed?

Suppose a browser requests to view financial transactions over a public network. If requests and responses travel in plaintext, an actor capable of observing the network path can read the content. In certain scenarios, an attacker can also tamper with data or impersonate the receiving endpoint. Encryption in transit helps protect content **while data travels between defined points**, and proper TLS can authenticate the communicating peer and detect in-channel data tampering.

However, merely stating "the app uses HTTPS" **does not prove the entire flow is protected**:

- The browser may talk HTTPS to an API gateway, while the gateway calls the backend over HTTP.
- A service may connect to a database in plaintext even though the public API is encrypted.
- A worker may send customer data to an unencrypted message broker or without verifying the broker's name.
- TLS may terminate at a load balancer and continue across another network zone without commensurate protection policies.
- A client enables TLS but skips certificate or hostname checks, allowing a spoofed endpoint to be accepted.
- An API returns wrong-tenant data over HTTPS: **the channel is protected**, yet authorization remains broken.

In **SECURITY_SECURITY_ASSURANCE**, "encryption in transit" is a **security control that must be evaluated with evidence** against security objectives, risk scenarios, environments, and deployed versions. The goal is not merely toggling an `ssl=true` flag, but **proving that paths needing protection are genuinely protected and cannot silently downgrade**.

### Three Properties TLS Can Support

| Property | What TLS Provides When Properly Configured/Verified | What TLS Does Not Solve by Itself |
| --- | --- | --- |
| **Confidentiality** | Application data does not appear in plaintext on the protected TLS channel segment | Data at endpoints, logs, caches, memory, exports, or unencrypted segments |
| **Integrity** | The recipient detects unauthorized modification in TLS records via integrity protection | Incorrect values produced by an authenticated application/actor itself |
| **Peer authentication** | Clients can verify the server; mTLS can also authenticate the client at the channel level | Resource read rights, tenant ownership, business purpose, and end-user identity |

**TLS does not mean end-to-end encryption across every component.** Every place TLS terminates can view plaintext before initiating a new TLS connection to the next hop. Termination points are **trust boundaries** requiring documentation and control.

## 2. Foundational Terminology

| Concept | Description | Example |
| --- | --- | --- |
| **TLS (Transport Layer Security)** | Protocol establishing a secure channel between communicating endpoints | HTTPS uses TLS |
| **HTTPS** | HTTP running over a TLS-protected connection | Browser calling `https://api.example.invalid` |
| **TLS server authentication** | Client verifies server identity via certificate and trust policy | Client confirms certificate validity for API hostname |
| **mTLS (mutual TLS)** | Both sides verify certificates/identities at the TLS layer | Service mesh authenticating caller workload via cert |
| **Public key certificate** | Document binding a public key to an identity, signed under PKI | X.509 certificate of an API server |
| **Private key** | Secret requiring protection, used by the server to prove key possession in the protocol | Private key paired with the server certificate |
| **CA (Certificate Authority)** | Authority signing certificates in a trust hierarchy | Public CA or internal organizational CA |
| **Trust anchor / trust store** | Source of CA keys/certificates trusted by the verifier | Java trust store or mesh trust bundle |
| **SAN (Subject Alternative Name)** | DNS/IP or URI identifier fields inside a certificate | `api.example.invalid` |
| **Handshake** | Phase negotiating protocols/keys and authenticating peers | TLS 1.3 handshake |
| **Cipher suite** | Combination of algorithms protecting traffic per TLS version | Policy-approved AEAD cipher suite |
| **AEAD** | Encryption combined with data integrity protection | AES-GCM or ChaCha20-Poly1305 |
| **PFS (forward secrecy)** | Reduces risk of decrypting past traffic if long-term keys are later compromised, when handshake uses appropriate ephemeral key exchange | Standard TLS 1.3 with ephemeral key exchange |
| **SNI** | Server name indicated by client in TLS handshake to select config/certificate | Multiple virtual hosts on a single IP |
| **ALPN** | Application-layer protocol negotiation over TLS channel | HTTP/2 or HTTP/1.1 |
| **TLS termination / re-encryption** | TLS ends at a proxy, which may open another TLS session to the backend | CDN → load balancer → API |
| **Certificate rotation/renewal** | Reissuing/replacing certificates and potentially private keys, updating trust on time | Renewing certificates before expiration |

**Having a certificate does not mean connections are encrypted.** A `server.p12` file on disk is merely a configuration/credential; you must verify the actual listener, protocol negotiation, client verification, and every data path.

## 3. Encryption in Transit vs. Encryption at Rest

| Scenario | Encryption in Transit | Encryption at Rest |
| --- | --- | --- |
| Client sends amount to API | Protects client–API segment via TLS | Does not address where the API writes data |
| Service writes to database | TLS for app–database connection | Volume/table/column encryption in database |
| Worker sends message | TLS for producer–broker and broker–consumer if required | Broker storage encryption and persisted records |
| API uploads file | TLS protects during upload | File needs protection in object storage, backups, exports |
| Backup transferred to DR region | TLS/secure tunnel for transfer stream | Backup and keys need protection at destination |

A system might pass encryption at rest while **still transmitting plaintext** to the database; or enforce TLS on every hop while leaving an object storage bucket open for overly broad reading. Therefore, **separate control IDs and conclusions** are needed for storage, transit, access, retention, and incident response.

## 4. Threat Model: What Can an Attacker Do on the Wire?

### 4.1. Assumptions to Examine

Never label "network = trusted" and ignore internal segments. Attackers could include:
- A party able to observe traffic on a shared network or misconfigured infrastructure zone.
- An actor modifying DNS/routes/proxies, attempting to redirect clients to a spoofed endpoint.
- A compromised internal workload or host capable of calling another endpoint.
- Someone authorized to modify ingress, service meshes, trust stores, or private keys.
- A CI runner authorized to issue/modify certificates or alter TLS configurations.
- An actor exploiting **fallback** to HTTP, legacy endpoints, unverified hostname connections, or proxy bypasses.

### 4.2. Example Risk Scenarios

| Risk ID | Scenario | Consequence | Control Direction |
| --- | --- | --- | --- |
| **RISK-TLS-01** | Browser sends credentials or personal data over HTTP | Content/session exposure within network attacker reach | Enforce HTTPS, avoid sensitive data on HTTP, HSTS where appropriate |
| **RISK-TLS-02** | Service calls backend in plaintext after gateway terminates TLS | Data exposure/tampering on inter-service network | TLS or mTLS on hops requiring protection, block plaintext |
| **RISK-TLS-03** | Client skips certificate/hostname verification | May accept spoofed endpoint under attack conditions | Trusted CA + SAN/hostname verification, negative tests |
| **RISK-TLS-04** | Worker trusts all certificates from an uncontrolled custom trust store | Spoofed endpoint within trust scope | Trust bundle governance, access control, and review |
| **RISK-TLS-05** | Server or client private key leaks | Peer impersonation/connection hijacking under applicable conditions | Key protection, short-lived credentials, rotation, incident response |
| **RISK-TLS-06** | Cert expires in production | Connectivity loss and business outage; creates pressure to disable validation | Monitoring, renewal, overlap rollout, safe rollback |
| **RISK-TLS-07** | mTLS not enforced on a secondary admin API | Bypass path to sensitive operations | Inventory listeners/routes and test access without client cert |
| **RISK-TLS-08** | PostgreSQL connection uses TLS without verifying server identity | Risk of connecting to wrong backend if network is intercepted | `verify-full` or equivalent driver mechanism |
| **RISK-TLS-09** | Channel is well-encrypted, yet API returns tenant B data to tenant A | Data exposure despite functional TLS | Object-level authorization, negative tests |
| **RISK-TLS-10** | TLS is established, yet proxy logs raw Authorization headers | Credential exposure at TLS termination point | Source logging policy, redaction, log access tests |

### Threat Path Diagram

~~~mermaid
flowchart LR
    CLIENT["Client / Browser"] -->|"TLS A"| EDGE["CDN / API Gateway"]
    EDGE -->|"Unencrypted HTTP?"| APP["Spring Boot API"]
    APP -->|"TLS B?"| DB[("Database")]
    APP -->|"TLS C?"| BROKER["Message Broker"]
    BROKER -->|"TLS D?"| WORKER["Worker"]
    WORKER -->|"TLS E?"| STORE[("Object Storage")]
    EDGE --> OBS["Gateway logs / traces"]
    APP --> OBS
    ATTACKER["Network attacker / compromised workload"] -. "Observe, redirect, bypass" .-> APP
~~~

Each label TLS A/B/C/D/E is **a distinct claim**. Observing that TLS A succeeds does not allow inferring that B, C, D, and E are encrypted and verify peers. Logging at endpoints represents **another exposure path** even when TLS transport is protected.

## 5. How Does TLS Work at the Level Needed for Security Assurance?

You do not need to write custom crypto to operate TLS, yet you must understand the steps well enough to define appropriate controls and tests.

### 5.1. TLS 1.3 Handshake – Simplified Explanation

~~~mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello (versions/capabilities, key share, SNI/ALPN if present)
    S-->>C: ServerHello + key share
    Note over C,S: Both parties derive session keys from appropriate key exchange
    S-->>C: EncryptedExtensions + Certificate + CertificateVerify + Finished
    Note over C: Verify certificate, hostname, trust, signature, and Finished
    C->>S: Finished
    C->>S: Protected application data
    S-->>C: Protected application data
~~~

This depicts a **TLS 1.3 full handshake with certificate-based server authentication**. TLS 1.3 has other cases such as PSK/resumption and mTLS, with extended or abbreviated sequences. Do not treat this diagram as an exact packet capture for every session.

### 5.2. Certificates and Peer Authentication

The client must resolve at least:

1. **Does the certificate chain lead to an appropriate trust anchor?**
2. **Is the certificate currently valid** and suited for server authentication per policy?
3. **Does the target connection name match an allowed identifier in SAN?** Do not merely compare a self-asserted string in the request.
4. **Are the protocol, algorithms, and key sizes** permitted under current policy?
5. **Are there additional conditions** like revocation policies, key usage, pinning/trust domains, or organizational cert requirements?
6. **Does the application genuinely terminate the connection** if validation fails, or silently fall back?

A **certificate signed by a trusted CA** does not by itself prove it belongs to the **right host**: hostname/SAN verification remains essential. Conversely, a correct-looking hostname in a URL does not prove the certificate was issued by a trusted issuer.

### 5.3. Public Keys and Session Keys

TLS typically uses **asymmetric cryptography** and certificates to handle authentication/trust establishment, then uses **symmetric session keys** to protect the bulk of application data. TLS 1.3 uses authenticated encryption cipher suites (AEAD) per negotiated configuration.

**Do not oversimplify TLS as "the server sends its public key, and the client encrypts all data with the public key."** That description fails to accurately reflect modern TLS protocols, particularly ephemeral key exchange and traffic key derivation.

### 5.4. Forward Secrecy and Its Limits

With proper ephemeral key exchange, **future compromise of a long-term private key** does not automatically allow decrypting previously recorded traffic. However, forward secrecy **does not protect** if an endpoint is compromised while handling plaintext, if traffic keys are extracted at that time, or when the channel terminates at an untrusted proxy.

### 5.5. TLS and HTTP/3

HTTPS can run HTTP/1.1 or HTTP/2 over TLS on TCP; HTTP/3 uses **QUIC**, integrating handshake/protection mechanisms based on TLS 1.3, which is **not TLS running over a standard TCP stream**. During assessment, inspect actual transport protocols and proxies rather than relying on a single TCP port scan to conclude all HTTPS paths are covered.

## 6. What TLS Does Not Automatically Protect

| Limitation | Why It Matters | Additional Control |
| --- | --- | --- |
| Plaintext at both endpoints | TLS protects the channel; endpoints read data after decryption | Host security, secret handling, access control, monitoring |
| Proxy termination | Proxies/CDNs can inspect requests/responses and create new hops | Trust boundaries, proxy IAM, re-encryption, logging policy |
| Network metadata | IP/port, traffic size/timing, and potentially target names depending on protocol/config remain observable | Data minimization, network/architecture design, metadata protection where fitting |
| Misconfigured API authorization | TLS does not decide tenant/object/action | App authorization, negative tests |
| Compromised server | Attackers on the endpoint can capture data after decryption | Runtime/IAM controls, threat detection, blast-radius limits |
| Client connects to wrong trusted endpoint | A destination with its own valid cert might not be the intended business endpoint | Destination allowlist, service identity, business-level validation |
| Logged data | Proxies/apps may record raw payloads post-TLS termination | Structured logging, redaction at source, permissions/retention |
| Data in backups/storage | TLS does not protect data at rest | Encryption at rest, key/retention/access controls |
| Out-of-scope services | Admin ports, legacy APIs, or direct IPs may exist | Asset/route inventory, bypass tests |

**TLS is not authorization.** A caller presenting a valid mTLS certificate still needs checks for **principal → action → resource → conditions** per business and IAM policies.

## 7. TLS, HTTPS, mTLS, and Deployment Environments

### 7.1. HTTPS at Public Entry Points

For a public API:

- Clients must use **HTTPS** for operations carrying sensitive information.
- Server certificates must be issued and verified for the exact hostname clients call.
- Policies must cover allowed protocols/ciphers, redirect management, and **HSTS** for websites/browsers where appropriate.
- Session cookies need protective attributes such as **Secure**, HttpOnly/SameSite per model, and sensitive tokens must not be passed in URLs.
- Legacy HTTP endpoints, secondary ports, and asset hostnames must be inventoried; do not test only the homepage.
- Paths from CDN/WAF/load balancers to origins must be assessed separately.

**Redirecting HTTP to HTTPS does not encrypt the initial HTTP request.** Never design flows where browsers send passwords or tokens over HTTP before redirecting. HSTS can reduce HTTP downgrade risks for browsers aware of the policy; preload design and rollout must weigh domain scope, HTTPS readiness, and operations.

### 7.2. TLS on Internal Connections

Being "inside a VPC" or "on Kubernetes" does not automatically prove channel safety. You must assess which networks/hosts can observe traffic and which tools/infrastructure are trusted; per the threat model, apply appropriate TLS or mTLS for service-to-service, database, broker, cache, and management paths.

Where a platform provides evidenced infrastructure-level encryption, the organization may evaluate its effectiveness and scope, but must never assume **every** service path is protected simply because a product offers an encryption feature.

### 7.3. mTLS for Service Identity

In mTLS, the server also requests/verifies the client's certificate; this can provide **peer workload identity** at the channel layer. However:

- Certificates must be issued to the right workload with a governed lifecycle.
- Client identity must be verified against an appropriate trust mapping/CA.
- **Authorization** must map authenticated identities to specific actions/resources.
- If mTLS terminates at a sidecar/proxy, the backend needs a **trusted mechanism to receive identity**, or authorization must be enforced at the proxy per an approved model.
- If direct routes bypassing the proxy exist, they must be blocked or enforce equivalent authN/authZ.

**Sharing a single client certificate across all services** reduces workload differentiation and increases blast radius if the private key leaks.

### 7.4. When Should You Not Trust mTLS Alone?

mTLS between `report-api` and `export-worker` does not ensure `export-worker` is authorized to export tenant B's report merely because it connected. If a worker consumes a queue message containing a `tenantId` supplied by an untrusted source, **job ownership, authorization, scope, and data** must be validated at the application layer.

## 8. TLS Termination Boundaries, Reverse Proxies, and Service Meshes

### 8.1. Transmission Path Patterns

~~~mermaid
flowchart LR
    BROWSER["Browser"] -->|"TLS 1"| EDGE["CDN / Ingress"]
    EDGE -->|"TLS 2 or HTTP"| API["Spring Boot API"]
    API -->|"mTLS 3"| WORKER["Internal Worker"]
    API -->|"TLS 4"| DATABASE[("Database")]
    API -->|"TLS 5"| BROKER["Message Broker"]
    WORKER -->|"TLS 6"| OBJECT[("Object Storage")]
~~~

Labels 1–6 **do not exist implicitly**. Assessors must gather evidence for every hop, including traffic traversing private links, sidecar proxies, or egress gateways.

### 8.2. Terminating at Ingress

When TLS terminates at ingress:
- Ingress sees plaintext requests/responses, making it a **trust point** whose permissions/monitoring require governance.
- Ingress can re-encrypt to the API using a new TLS session; the API's certificate must be verified by ingress per policy.
- If ingress calls the API over HTTP, you must **document a risk scenario and explicit decision** regarding that hop's acceptability per applicable requirements; do not label it "end-to-end encrypted."
- Headers like `X-Forwarded-Proto` or `X-Client-Cert` may be added by proxies, but backends must not trust them from untrusted clients unless direct access is locked down and proper trust is established.

### 8.3. Service Mesh

A service mesh can automatically issue short-lived certificates to workloads and use mTLS between proxies. However:

1. Does the mesh cover **all workloads and all ports** in scope?
2. Are there namespaces, bypasses, host-network pods, or direct routes skipping the sidecar/ambient dataplane?
3. Does permissive/optional mode allow plaintext?
4. Is identity bound accurately to ServiceAccount/workload, and who can alter mappings?
5. What are the actual authorization/ingress/egress policies at the proxies?
6. Can telemetry confirm TLS negotiation on each critical path?
7. Are trust domains, CA rotation, and certificate expiration controlled?

An "mTLS enabled" dashboard is a **configuration signal**, not proof that all application paths are encrypted or that every peer holds business authorization.

### 8.4. Egress and Third Parties

Services calling vendor APIs or object storage must verify destination certificates and hostnames using the actual client library, rather than testing solely from a laptop. If forced through an egress proxy, assess:
- Who verifies certificates and where?
- Is there TLS interception or terminate/re-encrypt?
- Can the proxy read raw payloads and retain logs?
- Are there alternative outbound paths via different IPs/proxies?
- When a vendor changes certificates/CAs, how are trust updates and outages handled?

**"The recipient has HTTPS" is insufficient** if the service uses options disabling certificate validation or falls back to an HTTP URL on error paths.

## 9. Policy-Based Protocol Selection and TLS Configuration

Do not publish an unconditional "forever-good cipher suite" table; algorithms, libraries, and external mandates evolve over time. Organizations need an **approved security standard**, referencing specific versions and tested in actual environments.

### Stable Principles

- Prefer modern TLS versions supported by policy/software; **TLS 1.3** is typically the right choice for new systems. **TLS 1.2** may be needed for compatibility if configuration and policy permit.
- Disallow obsolete protocols like SSLv2/SSLv3 or TLS 1.0/1.1 in new systems unless a genuinely valid exception evaluation applies; **do not report compliance** while weak versions remain accepted.
- Use **authenticated encryption** cipher suites appropriate for the TLS version and vetted libraries.
- Enforce hostname and trust chain checks on **every client path**; never handle certificate errors via `trustAll`.
- Clearly define **policies for client authentication**, key/cert types, CA trust bundles, and key provisioning.
- If legacy clients must be supported, define scope, timeframe, compensating controls, and modernization plans. Accepting weak TLS is a **risk condition**, not a security improvement.

### Two Critical Failure Categories

**Category A — TLS Present Without Trusted Peer Authentication:** TLS encryption can protect a channel to an attacker-controlled endpoint if the client trusts the wrong certificate/hostname. Test invalid CAs, wrong hostnames, and expired certs.

**Category B — Peer Authentication Present Without Full Coverage:** an active plaintext route or listener creates a bypass. Inventory every endpoint/hop and test prohibited paths, not just the primary connection.

## 10. Managing Certificates and Private Keys

An encryption-in-transit program must treat certificates/keys as **lifecycle-managed security assets**, not one-off files to forget.

### 10.1. Standard Lifecycle

~~~mermaid
flowchart TD
    A["Service identity + hostname + owner"] --> B["Issue key/certificate per policy"]
    B --> C["Store key safely, deploy, and establish trust"]
    C --> D["Client/server validate + operate"]
    D --> E["Monitor expiry, rotation, revocation signals"]
    E --> F{"Change / expiry / compromise?"}
    F -- "Renew/rotate" --> B
    F -- "Compromised/decommission" --> G["Revoke/restrict trust, replace key, verify"]
    G --> H["Remove credentials and review evidence"]
    F -- "Not yet" --> D
~~~

### 10.2. Private Key Management

- **Never put private keys in repositories, container images, build logs, or tickets.**
- Use secret management/volumes/filesystem protections suited for workloads with restricted read access.
- Define who can issue, view, replace, and revoke keys; segregate duties by risk.
- Specify requirements for **key generation**, custody, and key compromise scenarios; HSM/KMS or certificate management services may be used per architecture.
- Avoid reusing private keys across environments, especially production and development.
- Protect key copies in backups and during transit/mounting into workloads.
- For mTLS client certs, a leaked key allows client impersonation within scope; maintain incident response and test revocation/rotation.

### 10.3. Certificate Trust Paths

Clients use trust stores or trust bundles to verify chains. **Adding a new CA** expands trusted identities and therefore requires review.

- Public-facing endpoints typically rely on public CAs supported by devices/clients; internal services may use private CAs/mesh trust domains.
- For private CAs, establish processes to distribute/update trust roots, isolate environment boundaries, and protect issuance privileges.
- When rotating CAs/roots, consider a **trust overlap** phase so clients validate certificates cleanly during transition; test both acceptance of new certs and rejection of decommissioned ones.
- Never disable certificate/hostname verification as a "temporary fix" while waiting to import a CA.
- **Certificate pinning** can reduce certain threat-model risks yet creates outage hazards during rotation; never apply mechanically without a rollover plan.

### 10.4. Expiration and Service Outages

An expired certificate can prevent production services from calling databases or vendors. You need:
1. An inventory of hostnames/services/client identities, expiries, and owners.
2. Advance alerts based on **policy-defined thresholds**, rather than assuming one fixed day count.
3. Automated renewal where fitting, with rollback and testing.
4. Confirmation that processes actually **load the new certificate/key**; replacing files on disk does not guarantee server reload.
5. Post-rotation verification of certificate chains, SANs, key usage, client trust, and API paths.
6. Never assume renewal "succeeded" just because the cert-fetching job turned green; verify the effective runtime certificate.

### 10.5. Revocation and Incidents

Certificate status/revocation checks vary by client, PKI, and policy; **do not assume every TLS client checks CRL/OCSP or fails closed** in all environments. During key compromise response, consider **remaining validity, trusting systems, proxy caches, certificate pinning, trust stores, key rotation, and workload permissions**.

If private key exposure is suspected, do not just issue a new certificate and close the finding. Investigate leak scope, replace keys, handle trust of old keys via feasible mechanisms, review credentials, and detect abuse during the exposure window.

## 11. Java 17: Secure-by-Default HTTPS Client

Java 17 provides `java.net.http.HttpClient` supporting HTTPS with JVM TLS trust and peer hostname verification. Absent special requirements, **avoid writing custom SSLContext/TrustManager implementations**, as minor errors can disable server identity verification.

### 11.1. HTTPS-Enforced HttpClient Example

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLSession;

public final class HttpsClientCheck {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public record Result(
            int httpStatus,
            String tlsProtocol,
            String cipherSuite,
            String peerPrincipal) {}

    public static void requireHttps(URI uri) {
        if (uri == null || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalArgumentException(
                    "Endpoint must be an HTTPS URL with a hostname");
        }
    }

    public Result probe(URI uri)
            throws IOException, InterruptedException {
        requireHttps(uri);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        SSLSession session = response.sslSession()
                .orElseThrow(() -> new IllegalStateException(
                        "No TLS session information available"));

        return new Result(
                response.statusCode(),
                session.getProtocol(),
                session.getCipherSuite(),
                session.getPeerPrincipal().getName());
    }
}
~~~

**Significance:** the wrapper rejects HTTP URLs upfront, refuses automatic redirects to other endpoints, and retrieves TLS session info **after the client completes authentication under the active trust configuration**. HTTP 401 or 403 can still demonstrate a successful TLS handshake; HTTP status is **not a comprehensive authorization check**.

**Important limitations:**

- The code does not declare a protocol/cipher as PASS under every policy. Assessors must compare `tlsProtocol`/`cipherSuite` against the approved baseline.
- Trust behavior depends on **JVM runtime, trust store, system properties, and any application customizations**. Verify no other setting disables hostname/certificate verification.
- This is a demo GET request; never send real data during probing. Do not treat `probe` as testing every path, proxy, or region.
- Successful client connection to one endpoint does not prove gateway → backend, service → database, broker, or other ports use TLS.
- Do not write `SSLSession` or cert chains containing unnecessary details into production logs; capture only metadata needed for evidence.
- Integration tests for **wrong CA, wrong hostname, expired certificate, disallowed protocol, and plaintext redirects** must be run in authorized test environments with proper test servers.

### 11.2. Unit Tests Verifying Scheme Policy

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.net.URI;
import org.junit.jupiter.api.Test;

class HttpsClientCheckTest {

    @Test
    void acceptsHttpsUri() {
        assertDoesNotThrow(() -> HttpsClientCheck.requireHttps(
                URI.create("https://api.example.invalid/reports")));
    }

    @Test
    void rejectsPlainHttpUri() {
        assertThrows(IllegalArgumentException.class,
                () -> HttpsClientCheck.requireHttps(
                        URI.create("http://api.example.invalid/reports")));
    }

    @Test
    void rejectsRelativeUri() {
        assertThrows(IllegalArgumentException.class,
                () -> HttpsClientCheck.requireHttps(
                        URI.create("/internal/reports")));
    }
}
~~~

Unit tests **do not perform TLS connections**. They only prove logic blocks HTTP schemes if all call paths actually use the wrapper. Integration and runtime tests are needed to prove no other client silently bypasses validation.

### 11.3. Anti-Patterns to Reject

Do not use the following in real systems:
- A `TrustManager` that unconditionally returns "trust" for every certificate.
- Skipping hostname checks or allowing all hostnames.
- Using `curl -k` / equivalent client flags and treating results as valid TLS evidence.
- Allowing HTTP fallback when an HTTPS handshake fails.
- Copying production private keys into repositories so CI can "connect easily."
- Disabling certificate verification with the excuse "this is an internal network."

If a test environment uses self-signed CAs, the proper solution is typically **issuing a governed test CA and adding it to the test-only trust store**, while maintaining SAN/hostname checks. Never add a global bypass and forget to remove it on deploy.

## 12. Spring Boot: TLS for Inbound Services

### 12.1. Embedded Server TLS – Illustration

In a Spring Boot application with an SSL-capable embedded server, it may be configured as follows:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/etc/report-service/tls/server.p12"
    key-store-type: "PKCS12"
    key-store-password: ${SERVER_TLS_KEYSTORE_PASSWORD}
~~~

The example uses an environment variable placeholder sourced from a proper secrets mechanism. **Never hardcode passwords/keys** into config files, commits, build artifacts, or logs. File paths and certificates inside the keystore must match the actual hostname called by clients.

**Verification points:**
- Which runtime layer terminates TLS? Embedded server, ingress, sidecar, or load balancer?
- Are parallel HTTP listeners or open management/direct-IP ports exposed without matching policies?
- Does the served certificate have the right SAN/chain/expiry and key usage?
- Does the backend require client mTLS if standards mandate it?
- Who mounts/provisions secrets/passwords, and are read permissions properly scoped?
- Are health/metrics endpoints appropriately protected?
- Do file/cert rotations trigger server reloads, and do clients continue verifying properly?

**Do not enable in-app TLS just to "check a box" if the architecture specifies another termination layer without an overall assessment.** Map every hop and ensure each hop has commensurate controls.

### 12.2. mTLS on Embedded Servers

When client certificate verification is needed at the embedded server, settings like `server.ssl.client-auth: need` and a client CA trust store may be required per the Spring Boot/container version. Yet **mTLS is only meaningful if client certificates are verified and accurately mapped to workload identity/authorization**. If TLS terminates at a gateway/mesh, mTLS may be enforced there rather than directly in the controller.

Do not trust an `X-Client-Cert` header forwarded to the backend if clients can inject that header via a direct route or an unfiltering ingress. Design authenticated identity propagation strictly across protected boundaries.

### 12.3. Configuration Is Only Design/Implementation Evidence

Finding `server.ssl.enabled=true` in source **does not prove production loaded that configuration**. Profiles, environment variables, gateways, and different deployments can override it. You must cross-check **effective server configuration and actual handshakes** at the exact endpoint, runtime, and time.

## 13. TLS for PostgreSQL, Brokers, and Outbound Connections

### 13.1. PostgreSQL JDBC – Verification Mechanism Example

For the PostgreSQL JDBC driver, `sslmode=verify-full` is one way to require TLS while verifying both the server certificate and hostname per driver mechanics. Example URL with a specific CA file:

~~~yaml
spring:
  datasource:
    url: "jdbc:postgresql://db.prod.example.internal:5432/reporting?sslmode=verify-full&sslrootcert=/etc/report-service/ca/db-ca.pem"
    username: "report_service"
    password: ${REPORT_DB_PASSWORD}
~~~

**Illustrative only**, not a template compatible with every driver/PKI version. Real systems must confirm:
- The DB hostname matches the server certificate's **SAN**.
- CA files/trusts are scoped, updated, and protected properly.
- The driver actually applies `sslmode=verify-full` (or equivalent), un-overridden by other URLs/options.
- Live DB connections from the app use TLS and reject spoofed servers.
- DB credentials come from proper secret management, uncommitted.
- Databases, replicas, failover endpoints, and backup jobs are also protected per risk.

**Do not treat `ssl=true` as sufficient evidence of hostname verification**, because flag semantics and defaults differ across drivers/platforms. Check the exact contract of the deployed library and test its behavior.

### 13.2. Message Brokers/Queues

For Kafka, RabbitMQ, or other brokers, assess **at least two directions**:

1. Producer → broker: TLS and server auth, plus client auth per policy.
2. Broker → consumer: a separate channel with corresponding TLS, authN, and authZ.

If the broker cluster has replication/inter-broker traffic or management APIs, inventory those flows as well. `SSL`, `SASL_SSL`, and mTLS hold different configuration meanings depending on the product; one config string cannot apply universally.

**TLS does not solve topic/queue authorization.** An authenticated producer still needs topic publish policies; consumers need appropriate read permissions. Message payloads may persist on disk/DLQ post-transit and require separate retention/at-rest controls.

### 13.3. Outbound Object Storage and Vendors

Verify that service clients actually connect to HTTPS endpoints, validate certificates/hostnames, and do not switch to HTTP URLs upon SDK errors. Examine proxies, DNS overrides, bucket URLs, signed URLs, retries, and whether any custom HTTP transport was configured as trust-all.

If using certificate pinning or dedicated trust stores with vendors, ensure **rotation and incident response** mechanisms are in place to prevent outages and avoid disabling verification when vendors rotate certificates.

## 14. 0-RTT, Resumption, and Replay Risks

Modern TLS features **session resumption** and in some models supports sending early data (*early data/0-RTT*). Protecting the channel does not automatically eliminate all **replay** possibilities for application requests.

- 0-RTT in TLS 1.3 carries anti-replay limitations; **do not use it by default for state-changing/transactional requests**.
- For data-modifying requests, consider disabling/blocking early data or applying appropriate policies alongside application-layer idempotency/anti-replay.
- Never cite "sent over TLS 1.3" to skip checking token expiry, nonces, authorization, or transaction uniqueness.
- If a proxy/CDN enables this mode automatically, examine policies at the termination point and upstream behavior.

**Example:** if `POST /payments` is accepted via replay, an attacker can trigger business impact even without reading content on the wire. TLS and business idempotency are **two distinct objectives**.

## 15. Encryption in Transit and Key Management Challenges

In the **Encryption and Keys** chapter, distinguish:

| Key/Credential Type | Role | Assurance Focus |
| --- | --- | --- |
| TLS server private key | Proves server identity ownership in appropriate handshakes | Custody, issuance, rotation, key loss, expiry |
| Public certificate and CA chain | Allows recipient to verify public key/identity | Trust anchors, SAN, validity, and policy |
| Session/traffic keys | Protects traffic content of a single session | Protocol/cipher fit, PFS, endpoint exposure |
| Client private key (mTLS) | Proves client workload identity | Workload separation, key storage, revocation, identity mapping |
| CA root/intermediate key | Authorized to sign certificates within trust domain | Privilege limits, segregation of duties, HSM/PKI management |
| API key/OAuth token over TLS | Application-layer authN/authZ | Not logged, least-privilege scope, rotation/revocation |
| KMS key for data at rest | Protects at-rest/application data | Do not confuse with TLS traffic keys |

### Two Frequently Confused Points

**Channel encryption** does not mean database **data encryption keys** are handled by TLS. A KMS key serving encryption at rest has a different lifecycle and permissions from a TLS server private key.

An **mTLS client certificate** authenticates a peer, yet executing an API action still requires checking **business authorization**. Leaving a valid client cert active while removing a service account can allow the service to keep connecting unless proper revocation/authorization policies exist.

## 16. Security Requirements for Encryption in Transit

Requirements must specify **subject, behavior, scope, acceptance criteria, and evidence**. The examples below are not a fixed obligation table from an external standard.

| ID | Testable Requirement | Control / Owner | Evidence to Collect |
| --- | --- | --- | --- |
| **TLS-REQ-01** | Public endpoints carrying sensitive data process requests only via authenticated HTTPS | Edge/gateway TLS policy | Endpoint inventory, HTTP negative test, handshake report |
| **TLS-REQ-02** | Clients verify server CA/trust, SAN/hostname, lifetime, and algorithm policy | TLS client library config | Negative invalid-CA/wrong-host/expired-cert tests |
| **TLS-REQ-03** | In-scope app→DB/broker/vendor connections enforce appropriate TLS | Driver/SDK/network config | Connection tests, effective config, runtime session evidence |
| **TLS-REQ-04** | Hops post-TLS termination are protected per approved risk/standard | Re-encryption or mTLS, topology controls | Route map, ingress→backend tests, segmentation |
| **TLS-REQ-05** | No unpermitted HTTP/plaintext fallback on routes/listeners | Deny policy, redirect + HTTPS enforcement | Negative HTTP/bypass tests from representative zones |
| **TLS-REQ-06** | Where mTLS is required, peer clients must be authenticated and mapped to allowed service identities | CA/client cert trust, mesh policy | Valid/invalid/no-cert tests, identity/authorization evidence |
| **TLS-REQ-07** | Private keys and trust roots are governed with proper owners, permissions, and lifecycles | Secret manager/PKI, IAM, rotation | Inventory, access reviews, renewal/rotation tests |
| **TLS-REQ-08** | Active TLS policies and certificates are monitored for expiry, algorithms, and drift | Observability/PKI monitoring | Alert tests, effective cert snapshots, reviews |
| **TLS-REQ-09** | Changing ingress, proxies, clients, certificates, or CAs triggers retesting | CI/change management | Change IDs, config diffs, test/deploy refs |
| **TLS-REQ-10** | TLS termination points do not log raw secrets/data out of scope | Logging/data minimization | Synthetic marker tests, log source coverage |
| **TLS-REQ-11** | Authenticated workloads remain restricted by resource permissions | App/service authorization, IAM | Positive/negative action/resource/tenant tests |
| **TLS-REQ-12** | Assessors can trace each claim to real environments/versions/routing | Evidence register | Risk-control-test-evidence mapping, reviewer signoff |

When mandating **TLS 1.3 only** or specific certificate limits, draw from the **applicable security standard**, embed the exact version into requirements, and test precisely. Do not hardcode arbitrary numbers across all assets without justification.

## 17. Test Plan: Verifying Both Encryption and Identity

### 17.1. Positive, Negative, and Failure-Mode Tests

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **TLS-T01** | Valid HTTPS endpoint, cert matches hostname, trusted CA | Handshake succeeds, protocol/cipher matches policy |
| **TLS-T02** | Call endpoint directly via HTTP | Sensitive data not sent over HTTP; endpoint/redirect follows rule |
| **TLS-T03** | Test server presents cert from untrusted CA | Client rejects |
| **TLS-T04** | Test server presents cert with wrong SAN/hostname | Client rejects |
| **TLS-T05** | Test server uses expired/not-yet-valid cert | Client rejects per policy |
| **TLS-T06** | Client requests disallowed version/protocol | Handshake rejected |
| **TLS-T07** | mTLS endpoint without client certificate | Rejected prior to privileged operation |
| **TLS-T08** | mTLS client certificate from unauthorized CA/identity | Rejected by trust policy or authorization |
| **TLS-T09** | Direct call to backend via HTTP port bypassing ingress | Blocked or handled under scoped approved exception |
| **TLS-T10** | PostgreSQL TLS connection to server with valid cert/hostname | Succeeds; actual driver session meets rules |
| **TLS-T11** | PostgreSQL connection to spoofed/wrong-hostname server | Does not proceed in `verify-full` mode |
| **TLS-T12** | Producer/consumer connecting to broker | TLS and peer identity verified for all in-scope flows |
| **TLS-T13** | Planned cert/CA rotation | New cert active; clients do not disable verification; old cert handled per rule |
| **TLS-T14** | Certificate nearing expiry or renewal job fails | Alert reaches owner per policy threshold/mechanism |
| **TLS-T15** | Gateway terminates TLS, unauthenticated backend | Gap detected or approved control verified for that hop |
| **TLS-T16** | Outbound SDK receives HTTP redirect or fallback HTTP endpoint | Sensitive tokens/payloads not sent over unpermitted channels |
| **TLS-T17** | Proxy/APM enables raw body logging during TLS handling | Detected; secrets and sensitive data not logged against rules |
| **TLS-T18** | Client holds valid mTLS cert but lacks user/resource permissions | Authorization still denies |
| **TLS-T19** | Route, port, hostname changes or HTTP/3 endpoint added | Traffic map and tests updated |
| **TLS-T20** | Trust store or scanner loses permissions/source data | INCONCLUSIVE/FAIL per rule, never auto-marked PASS |
| **TLS-T21** | A key/cert is flagged compromised | Revoke/rotate workflow, trust check, and evidence triggered |
| **TLS-T22** | 0-RTT/early data to non-idempotent operation | Unpermitted replay risk not accepted |
| **TLS-T23** | DR/failover switches connection to different hostname/region | CA/SAN/trust/TLS and IAM re-verified |
| **TLS-T24** | Service mesh has out-of-scope workloads or permissive mode | Bypass/plaintext detected, finding/limitation reported |

### 17.2. Collecting Trustworthy Evidence

A TLS scan run from a laptop observes only **the laptop's network path at the time of testing**. It does not automatically represent:
- Services calling backends from different Pods/regions.
- Database connections inside private networks.
- Internal traffic behind proxy termination.
- HTTP/3 over QUIC/UDP.
- Alternate listeners on management ports.
- Endpoints serving different hostnames, or client configs skipping verification.

Combine **desired + actual configs**, **authorized path testing**, and **runtime session/certificate evidence** from each source.

### 17.3. Manual Verification Commands in Authorized Environments

Example on a host with an appropriate OpenSSL build:

~~~bash
openssl s_client \
  -connect api.example.invalid:443 \
  -servername api.example.invalid \
  -verify_hostname api.example.invalid \
  -verify_return_error
~~~

This illustrative command helps **observe the TLS handshake and client-side chain/hostname verification**, provided the tool's trust anchors are properly configured. It is **not a full audit** and does not verify internal hops or overall application security. Never use `-verify 0` or bypass verification to prove a control passes.

Do not connect to external assets you lack permission to test; use authorized environments/endpoints. Do not store private keys or bearer tokens in test logs.

### 17.4. Post-Change Verification

For example, after replacing a certificate:
1. Confirm the new/existing private key is managed per policy.
2. Reconcile the certificate actually served on **every inventoried endpoint**, not just the updated file.
3. Check hostname, CA chain, expiry, protocol, and client handshakes from representative network vantage points.
4. Check mTLS trust/identity mappings if applicable.
5. Test app-to-DB, broker, vendor, and critical clients/versions.
6. Monitor error events during rollout.
7. Retain deployment/config IDs, timestamps, reviewers, and negative test outcomes.
8. If failures/bypasses appear, log findings, remediate, and **retest**, rather than just turning dashboards green.

## 18. Presenting Scope-Accurate Assurance Conclusions

An overly broad claim is:

> "All system data is securely encrypted in transit."

This is difficult to prove given multiple paths, endpoints, client versions, and third parties. A better claim:

> **CLAIM-TLS-01:** Within the scope of `report-api` production deployment `D-2026-11-28`, supported HTTP clients connect via HTTPS using a server certificate with valid CA/hostname/validity; gateway-to-`report-api` and `report-api`-to-`reporting-db` use TLS channels meeting the approved version baseline. Out-of-scope endpoints and connections are listed separately.

**Verification point:** a claim can only pass if artifacts exist for every stated segment; do not rely on a single browser HTTPS screenshot.

### Traceability Chain

~~~text
RISK-TLS-02: Plaintext on ingress → backend hop
  -> OBJ-CONF-01: Prevent sensitive data exposure on protected transit paths
  -> TLS-REQ-04: Hops after TLS termination must be protected per policy
  -> CTRL-TLS-04: Re-encryption + peer certificate verification
  -> TLS-T09/T15: Bypass/plaintext test from approved zone
  -> EV-TLS-04: Route map + runtime config + tests + deployment ID
  -> FIND-TLS-04: Backend HTTP remains reachable outside allowed conditions
  -> REMED-TLS-04: Restrict routes and add TLS, deploy, retest
  -> RISK-REVIEW-04: Residual risk, exception, and authorized decision
~~~

### Sample YAML Evidence Record

Values inside `<...>` are placeholders, **not verified evidence**:

~~~yaml
assessment_id: TLS-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
standard_ref: "<TLS_BASELINE_ID_AND_VERSION>"
environment: production
service: report-api
claim_id: CLAIM-TLS-01
risk_ids: [RISK-TLS-01, RISK-TLS-02, RISK-TLS-03]
requirement_ids: [TLS-REQ-01, TLS-REQ-02, TLS-REQ-03, TLS-REQ-04]
control_ids: [CTRL-TLS-01, CTRL-TLS-04]
scope:
  asset_inventory_ref: "<ENDPOINT_AND_HOP_INVENTORY>"
  paths:
    - "browser -> api-gateway"
    - "api-gateway -> report-api"
    - "report-api -> reporting-db"
  hostnames: ["<AUTHORIZED_SERVICE_NAMES>"]
  excluded_paths: "<KNOWN_NOT_ASSESSED_ENDPOINTS_OR_REGIONS>"
architecture:
  trust_boundary_ref: "<APPROVED_DFD>"
  termination_points: ["<PROXIES_LOAD_BALANCERS_INGRESSES>"]
  certificate_owner: "<PKI_OWNER>"
  trust_store_policy_ref: "<APPROVED_TRUST_CONFIGURATION>"
implementation:
  code_commit: "<GIT_COMMIT>"
  artifact_digest: "<IMAGE_OR_BUILD_DIGEST>"
  deployment_id: "<ACTUAL_PRODUCTION_DEPLOYMENT>"
  config_snapshot_ref: "<RUNTIME_TLS_AND_ROUTE_CONFIGURATION>"
  certificate_metadata_ref: "<SANITIZED_CERT_CHAIN_AND_EXPIRY>"
verification:
  tested_at: "<ISO_8601_UTC>"
  test_ids: [TLS-T01, TLS-T02, TLS-T03, TLS-T04, TLS-T09, TLS-T10]
  positive_result_ref: "<TRUSTED_ENDPOINT_HANDSHAKE>"
  negative_result_refs:
    - "<WRONG_CA_AND_HOSTNAME_REJECTION>"
    - "<HTTP_OR_BYPASS_REJECTION>"
  observed_protocols_ref: "<NEGOTIATED_PROTOCOL_REPORT>"
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<AUTHORIZED_ASSESSOR>"
control_operations:
  certificate_rotation_ref: "<LAST_VERIFIED_RENEWAL>"
  expiry_alert_ref: "<ALERT_TEST_AND_OWNER>"
  incident_response_ref: "<KEY_COMPROMISE_RUNBOOK>"
findings: ["<FINDING_IDS_IF_ANY>"]
exceptions: ["<APPROVED_EXCEPTION_IDS_IF_ANY>"]
residual_risk: "<RISK_REVIEW_RATIONALE>"
limitations: "<GAPS_IN_PATHS_TIME_OR_CLIENT_COVERAGE>"
reassessment_triggers:
  - "Certificate/key/CA/issuer/trust store change"
  - "New endpoint, proxy, mesh, client, DB, broker or DR region"
  - "Security incident, vulnerability, expired certificate or drift"
~~~

### Three Evidence Layers

| Layer | Artifact | Limitation |
| --- | --- | --- |
| **Design** | DFD, security standard, approved TLS baseline, PKI design | Does not prove deployment |
| **Implementation/test** | IaC, Spring Boot config, JDBC parameters, CI/integration tests | Does not prove real runtime hasn't drifted |
| **Operational effectiveness** | TLS handshake from proper zones, cert metadata, effective routes/IAM, negative tests, rotation events | Does not prove untested endpoints/environments |

A certificate expiry record may prove **cert validity periods**, yet it does not prove clients validate hostnames or hop traffic uses TLS. State **the objective of each evidence item** and never stitch unrelated artifacts into a PASS conclusion.

## 19. Assessment Statuses and Exception Handling

| Status | Meaning | Handling |
| --- | --- | --- |
| **PASS** | Sufficient in-scope evidence that the requirement is met | Retain scope, version, timestamp, and reviewer |
| **FAIL** | Flaw observed, e.g., plaintext bypass or client accepting spoofed cert | Finding, risk prioritization, remediation, retest |
| **INCONCLUSIVE** | Insufficient evidence or missing path/zone/client coverage | Do not mark PASS; supplement verification |
| **NOT_RUN/OVERDUE** | Testing/rotation activity not executed or overdue | Triage and assess gap risk |
| **EXCEPTION_APPROVED** | Authorized decision for deviation under specific conditions/deadlines | Keep technical status separate and monitor residual risk |

### Finding Example

**FIND-TLS-01:** gateway accepts HTTPS yet routes to `report-api` over HTTP in a production namespace not covered by an approved exception.

Steps:
1. Verify **path, namespace, source/destination, data, actor, timing**, and whether the route is still active.
2. Assess risk: who can observe/modify traffic on the hop, is sensitive data present, and are any infrastructure controls already verified?
3. Design an appropriate fix: TLS re-encryption/mTLS or approved mechanism; do not assume flipping one flag suffices.
4. Deploy per change management; verify certificates/hostnames/trust and network paths.
5. Run valid positive and plaintext/direct-bypass negative tests.
6. Verify health checks, rollouts, and failovers aren't broken per architecture.
7. Record runtime configs, test results, deployment IDs, reviewers, and scope.
8. Close the finding only upon **retest proving the control passes**, or track via a separate risk decision; never turn FAIL to PASS simply because a ticket closed.

### Compensating Controls Do Not Automatically Equal Primary Controls

For a legacy service not yet supporting TLS on a specific hop, network isolation/protected tunnels, workload segmentation, and detection may be considered **risk-reduction candidates**. However, you must prove they address the exact threat path, have no bypasses, carry formal approval, deadlines, and a primary remediation roadmap. Never declare "private subnet equals TLS" when policy mandates encryption and peer authentication.

## 20. Continuous Operations: Certificates, Config, and Drift

TLS security assurance is **an ongoing activity**, not a one-time check at service launch.

### Reassessment Triggers

| Trigger | Verification Question | Updated Evidence |
| --- | --- | --- |
| New endpoint/hostname/region | Does the endpoint have TLS, valid cert, and inventory entry? | Route list, handshake, SAN/CA test |
| Ingress/CDN/load balancer change | Where does TLS terminate, how is the next hop protected? | DFD/config diff, runtime traffic tests |
| HTTP client/JDK/library change | Are default trust, protocols, redirects, and hostname checks intact? | Dependency/build, integration negatives |
| PostgreSQL driver/DB endpoint change | Do `verify-full` and CA trust still apply? | Effective connection config, spoof/hostname test |
| Broker/queue/storage change | Transit channels, authN/authZ, and payload retention | Connection matrix, access tests |
| Leaf certificate rotation | Do clients verify the new cert; is the old one handled cleanly? | Cert metadata, handshake, renewal record |
| CA/trust bundle rotation | Is trust overlap working; does old cert lose trust on schedule? | Trust config, positive/negative tests |
| Compromised private key | Blast radius, exposure duration, revocation/rotation, incident | Incident evidence, trust update, retest |
| Service mesh/permissive enabled | Are there plaintext paths or flawed identity mappings? | Mesh policy, bypass test, telemetry |
| DR/failover change | Are TLS/cert DNS accurate in the standby region? | Failover rehearsal, RTO/RPO, and TLS verification |
| Lost scanner/collector | Does the dashboard still see enough sources to score PASS? | Source health, coverage, finding |
| Expired audit finding/exception | Does residual risk require a fresh decision? | Remediation, retest, approval |

### What a Proper Dashboard Should Show

- **% of inventoried hops** and % of hops with verified TLS.
- Endpoints/certificates nearing expiration, owners, and time remaining.
- Non-compliant protocols/ciphers on **live paths**.
- Detected plaintext routes or client verification bypasses.
- Integration/negative test coverage by environment/version.
- Age and outcomes of runtime evidence; most recent rotation/retest.
- Open findings/exceptions, deadlines, and risk-acceptance authorities.
- Status of scan and telemetry sources; **INCONCLUSIVE when data sources fail**.

Do not report a KPI "100% unexpired certs" and infer "encryption in transit is secure": an unexpired cert can still have a wrong hostname, a client bypassing verification, or a proxy calling the backend via HTTP.

## 21. Roles and Decision-Making Authority

| Role | Responsibility | Typical Evidence |
| --- | --- | --- |
| **Service Owner / Tech Lead** | Inventories data flows, endpoints, protection targets, and dependencies | DFD, inventory, requirement mapping |
| **Developer** | Uses secure client/server TLS libraries, avoids trust bypasses; integration tests | Source/PR, Java/JUnit tests, build refs |
| **Platform/Ops/SRE** | Ingress, proxies, service mesh, TLS policies, cert deployment, DB/broker connectivity | Runtime configs, cert inventory, monitoring, rotation |
| **PKI/IAM/Secrets Team** | CAs, trust roots, certificate/key issuance, permissions, and lifecycles | PKI policy, key access reviews, rotation records |
| **Security/AppSec** | Threat models, standards, negative tests, proving control effectiveness | Risk register, test plans, findings |
| **Data/Privacy Owner** | Classifies data traversing channels, assesses impact and sharing | Data catalog, purpose and sensitivity mapping |
| **Risk Owner / Authority** | Decides treatment or acceptance of residual risk within authority | Exception/risk treatment, expiry |
| **Assessor/Audit** | Evaluates design and operating effectiveness, limitations, retests | Assessment/evidence register, reviewer record |

Small organizations may combine roles, yet must clarify **who issues/trusts CAs, who deploys, who verifies, who reviews, and who holds risk-acceptance authority**. Never allow an operator during an outage to unilaterally "disable SSL verification" without proper control/approval mechanisms.

## 22. Case Study: Green HTTPS Yet Backend Still Plaintext

### Context

An e-commerce platform runs on Java/Spring Boot:
- Browsers call `https://shop.example.invalid` via CDN.
- CDN terminates TLS and calls an API gateway.
- Gateway connects to `orders-api`.
- `orders-api` uses PostgreSQL and emits events to a message broker.
- `export-worker` consumes events to generate customer CSVs.
- DR region holds a database replica and a standby ingress.

Initial dashboards reported "HTTPS enabled: PASS," yet a technical audit uncovered:

1. Gateway to `orders-api` was using HTTP due to legacy configuration.
2. The JDBC URL contained `ssl=true` without verifying actual hostname/trust config.
3. A consumer in one namespace sent messages to the broker over a plaintext listener.
4. A Java client connecting to a vendor used a custom `TrustManager` written to skip certificate checks during testing; that config reached production.
5. The DR ingress certificate was about to expire and lacked an owner.
6. The gateway had a debug mode logging raw `Authorization` headers.
7. An admin API had a direct IP route bypassing the gateway.

### Finding Analysis

| Finding | Why Dangerous? | Evidence/Tests Required |
| --- | --- | --- |
| **F-TLS-01:** HTTP gateway→backend | Browser HTTPS does not protect post-termination hops | Route/traffic config, backend HTTPS/mTLS handshake, bypass test |
| **F-TLS-02:** DB TLS lacks hostname verification | TLS presence doesn't prove connecting to right DB | JDBC effective settings, wrong-host/CA tests |
| **F-TLS-03:** plaintext broker listener | Customer data may travel unprotected | Listener inventory, producer/consumer config, runtime tests |
| **F-TLS-04:** trust-all client | Spoofed endpoint can be accepted | Code review, invalid-CA/hostname negatives, deployed client |
| **F-TLS-05:** DR certificate lacks owner | Outage risk upon failover | Inventory/expiry monitoring, failover + TLS test |
| **F-TLS-06:** token in gateway logs | TLS termination exposes secrets into log stores | Logging config, marker tests, incident assessment |
| **F-TLS-07:** direct IP admin route | Bypasses stated gateway/mTLS/policy | Route map, direct access negative test, IAM authorization |

### Controlled Remediation Steps

1. **Inventory flows:** every host, port, proxy, DB, broker, DR, vendor, and actor; classify traversing data.
2. **Prioritize severe exposures:** plaintext routes carrying customer data, trust-all verification, direct admin paths, token logs.
3. **Design per-hop standards:** server CA/hostname verification, TLS/re-encryption or mTLS per trust model, no policy-violating fallbacks.
4. **Fix clients and drivers:** remove custom trust-all, use governed trust stores, verify driver hostname enforcement.
5. **Fix ingress/brokers:** close unpermitted listeners, expand coverage to backends/consumers, verify bypass paths.
6. **Fix logging:** stop logging raw tokens; assess exposure window, rotate/revoke if needed per incident workflow.
7. **Manage DR certificates:** assign owners and automated renewal/alerts, test failover within authorized scope.
8. **Deploy and retest:** verify correct cert names, wrong-CA/wrong-host rejection, all hops, direct routes, and log sources.
9. **Record evidence:** config snapshots, deployment/image digests, test runs, reviewers, limitations, and residual risks.
10. **Close findings properly:** do not mark PASS merely because one HTTPS connection succeeded; provide control-by-control evidence.

### Writeable Assurance Conclusion

> Within the scope of `browser→edge`, `edge→orders-api`, `orders-api→database`, and `orders-api→broker` flows in the assessed production deployment, TLS was verified against applicable standards, invalid certificates were rejected in controlled negative tests, and no in-scope plaintext direct routes remained. Unverified DR/vendor/legacy flows are documented separately.

This conclusion **is valid only with real artifacts** for the stated paths; never copy a case study description as an audit result for a live system.

## 23. Practical Exercise

**Scenario:** an organization operates `payment-api` in Spring Boot, `billing-worker`, PostgreSQL, a message broker, an API gateway, and a vendor fraud service. During review:

- Client→gateway uses HTTPS, yet gateway→payment-api has an HTTP hop.
- One microservice uses `HttpClient` with a custom trust store lacking an owner/review.
- The DB connection uses `ssl=true`, unclear whether hostname is verified.
- The broker has both SSL and plaintext ports, both reachable from the worker.
- mTLS applies only to some Pods; another namespace runs in permissive mode.
- The service certificate nears expiry and a renewal job runs, yet the app does not auto-reload.
- Proxy debug logs contain Authorization headers.
- The DR region has a hostname differing from the current certificate's SAN.

### Tasks

1. Draw a **DFD showing trust boundaries and TLS termination points** for the entire payment flow.
2. Write at least **six risk scenarios** detailing actor, data, path, and consequence; distinguish network confidentiality from authorization.
3. Define **security requirements** for client/gateway/backend/DB/broker/vendor and DR; name control owners.
4. Design **eight negative tests**, including at least plaintext route, invalid CA, wrong hostname, missing client cert, direct-bypass, protocol downgrade, expired certificate, and plaintext broker.
5. Propose a **cert/CA rotation** plan avoiding outages without disabling verification; specify runtime evidence proving the new cert is served.
6. Analyze why `ssl=true`, "green HTTPS," and a mesh dashboard saying "mTLS enabled" **are insufficient for an overall PASS**.
7. Write an **assurance record** containing risk/requirement/control/test/evidence IDs, actual deployment, hostnames, certificate metadata, reviewer, conclusion, and limitations.
8. Propose how to handle proxy logs containing tokens without copying additional raw secrets into tickets.
9. During DR failover, which hops, hostnames, trust stores, and service identities must be re-verified?
10. Specify who holds authority to approve an exception when a legacy service cannot yet upgrade to TLS, and what conditions the exception record must include.

### Sample Guidance

| Issue | What Needs Remediation | Evidence |
| --- | --- | --- |
| Gateway→backend HTTP | Re-encryption/mTLS or policy-compliant solution; block bypasses | Route map, handshake, negative test |
| Ownerless trust store | Manage CA, change rights, and wrong CA/host tests | Trust policy, config, invalid-cert rejection |
| Ambiguous DB `ssl=true` | Use `verify-full` mechanism aligned with driver/PKI | JDBC config, handshake, and wrong-host test |
| Plaintext broker | Inventory producers/consumers, close or isolate non-compliant listeners | Listener inventory, connection policy, negative test |
| Permissive mesh | Enforce strict mode on in-scope workloads, verify no plaintext routes | Mesh config, runtime telemetry, bypass test |
| Cert not reloading | Design reload/rollout, verify new cert actually served | Rotation run, cert metadata/expiry, client test |
| Tokens in proxy logs | Strip raw headers, assess incident, rotate/revoke if needed | Sanitized config/tests and timeline |
| DR SAN mismatch | Align issuance and matching hostname/trust, test failover | DR endpoint handshake and continuity evidence |

**Advanced question:** a team enforces mTLS across every workload yet grants `billing-worker` permission to read all bank accounts and export data for every tenant. Can the encryption-in-transit control PASS within the tested scope while **overall security assurance still FAILS**?

**Guidance:** **transport encryption/peer authentication** can PASS on verified paths, yet **least privilege/object authorization** is a separate control that has failed. Never use the strength of mTLS to rationalize overly broad access privileges.

## 24. Common Mistakes

| Misconception | Why Wrong? | Right Practice |
| --- | --- | --- |
| "A browser padlock means all services are encrypted." | Reflects only the client leg to the viewed endpoint | Inventoried hops, route tests, and runtime evidence |
| "Gateway has TLS so backend HTTP is always safe." | Proxies terminate; plaintext can cross another boundary | Assess hop/risk, re-encrypt/mTLS where needed |
| "Self-signed certs mean validation must be turned off." | Can configure test trust anchors and keep SAN checks | Managed test CA/trust store, negative tests |
| "A CA-signed cert is enough." | Must verify exact hostname, validity, and policy | Chain/SAN/usage/expiry, handshake tests |
| "Hostname checks slow dev down; enable in prod later." | Testing misses bugs, trust-all code leaks to prod | Validate across all environments with proper PKI |
| "mTLS means access to every internal API." | Peer authentication does not replace object/resource authorization | Principal mapping and policy checks |
| "TLS 1.3 solves transaction fraud." | Replay/idempotency and business authorization belong to other layers | Transaction controls, anti-replay where needed |
| "ssl=true means server identity is verified." | Driver configs differ; ambiguous flag | Verify-full/equivalent and wrong-host tests |
| "New cert file on disk means rotation is done." | Server may not have reloaded or client lacks new CA trust | Runtime cert, client tests, expiry alerts |
| "Unexpired cert means channel is secure." | Wrong SAN/CA, weak protocol, bypass, or leaked private key | Policy + tests + operational evidence |
| "Internal networks need no encryption or auth." | Compromised workloads/insiders can observe or spoof | Threat modeling and boundary protection |
| "Green mesh dashboard means zero plaintext." | Per-workload and per-route policies may differ | Permissive/bypass validation |
| "TLS prevents tokens leaking in logs." | Termination points see plaintext and can log tokens | Source logging policy and tests |
| "Successful TLS proves API authorization works." | TLS does not check tenant/object/action | Independent security authorization tests |
| "Scanning one IP proves the whole system." | Misses hostnames, zones, ports, proxies, DBs, brokers, QUIC | Inventory + multi-zone tests + limitations |
| "Expired cert is purely an availability issue." | Can trigger verification bypasses during incident response | PKI lifecycle, no-bypass rules, incident response |
| "Approved exception means control PASS." | Accepting residual risk differs from technical effectiveness | Keep technical status and approvals separate |
| "Manifest fixed means finding can close." | Live deployment/routes may still be wrong or undeployed | Actual runtime config, tests, reviewer |
| "No plaintext in capture means none exists." | Capture may target wrong interface/zone or miss sources | Coverage/health; conclude INCONCLUSIVE if missing |

## Key Takeaways

- **Encryption in transit** protects data **over authenticated, encrypted connection segments**; it does not replace encryption at rest, object authorization, log protection, or endpoint security controls.
- **Proper TLS requires verifying peer identity**: certificate chain, trust anchor, SAN/hostname, validity, and policy-approved algorithms; HTTPS or `ssl=true` alone is insufficient evidence.
- **Every TLS termination and hop** is a distinct unit to analyze, implement, and test: client, ingress, service, database, broker, storage, vendor, and DR.
- **mTLS authenticates both client and server**, yet still requires mapping workload identities to privileges and blocking bypass paths.
- **Private keys, CAs, certificates, and trust stores** require owners, permissions, rotation/renewal, expiry alerts, and compromise procedures; new certs must be verified **active at runtime**.
- **Encryption in transit is a control in the security assurance chain**: risk → security requirement → control → positive/negative tests → evidence → audit finding → remediation/retest.
- **Without sufficient evidence, never auto-conclude PASS**; accurately report FAIL/INCONCLUSIVE, scope limits, and residual risks, and reassess upon network, workload, issuer, cert, SDK, gateway, or DR changes.
