# Encryption in Transit

## 1. Opening Scenario: Is the Browser Padlock Icon Enough?

A learning platform lets students submit assignments and view grades at `https://learning.example.test`. The browser reports a secured connection. Operations therefore concludes "data is encrypted in transit."

However, the real architecture spans multiple hops:

1. Browser → CDN/public load balancer: **HTTPS**.
2. Load balancer → Spring Boot application: **plaintext HTTP** over a shared internal network.
3. Spring Boot → PostgreSQL storing grades and emails: connection configured with TLS optional.
4. Reporting job → message broker: a listener uses plaintext due to legacy configuration.
5. Service → object storage holding certificates: HTTPS, yet a debug proxy logs full request bodies.
6. A CSV export file for a partner is downloaded over HTTPS, while the signed URL and all personal data inside the file are written to service logs.

Even when the first hop uses HTTPS properly, **subsequent hops, endpoints, copies, and logs can still create data exposure risks**. Conversely, enabling TLS on every hop does not make an authorized account read less data, does not strip unneeded collected info, and does not replace retention workflows.

**Encryption in transit** is the use of cryptographic mechanisms across communication channels to protect content while traversing networks, typically combining **confidentiality, integrity, and channel endpoint authentication** depending on the protocol. For web applications, the typical mechanism is **TLS**, used in HTTPS, certain database connections, message brokers, and service-to-service links.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the **Encryption in transit** lesson belongs to the **Encryption** chapter. It ties into building classification and data minimization policies from inventory, labeling, and purpose definition through sharing, masking, retention, deletion, and safeguarding logs, copies, and test data across the entire lifecycle.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **encryption in transit**, **encryption at rest**, **end-to-end encryption**, **authentication**, **authorization**, and **data minimization**.
2. Explain the roles of TLS, X.509 certificates, trust anchors, hostname validation, certificate chains, key exchange, and authenticated encryption.
3. Design a **data flow inventory** identifying every hop across browser, CDN, ingress, Spring Boot, databases, message brokers, object storage, and vendors.
4. Distinguish **TLS termination**, **TLS re-encryption**, **TLS passthrough**, **mTLS**, and service meshes; locate unintended plaintext hops.
5. Design environment-appropriate TLS clients/servers, rejecting invalid certificates or hostnames without using `trust-all`/`verify=false` workarounds.
6. Connect transit encryption with **data labels, purposes, audiences, access permissions, logs, exports, backups, and retention**.
7. Write illustrative configs for Spring Boot, Java HttpClient, PostgreSQL JDBC, reverse proxies, and a message broker.
8. Build positive/negative tests and verification evidence for transit hops, including certificate rotation, misconfigurations, and incident scenarios.

## 2. What Does Transit Encryption Protect, and What Does It Not?

### 2.1. Three Core Properties of a Properly Verified TLS Channel

| Property | Meaning | Example |
| --- | --- | --- |
| **Confidentiality** | Traffic crossing the network is encrypted, reducing readability by wire observers | A Wi-Fi eavesdropper cannot read the HTTP request body |
| **Integrity** | Protects against undetected unauthorized modification of packets in the channel | A man-in-the-middle cannot silently alter grading JSON while the TLS session accepts it as valid |
| **Peer authentication** | Client/server can verify the other party's identity via certificates and trust policy | The browser verifies it is connected to the true hostname, not an impostor server |

These guarantees are meaningful only when **algorithms, implementations, configurations, certificate checks, keys, and endpoints** are properly governed. If a client disables certificate verification, traffic may still be encrypted—directly to **an impostor server** that decrypts it there.

### 2.2. What TLS Does Not Solve on Its Own

TLS **does not** automatically:

- Decide whether student A is allowed to view student B's gradebook.
- Stop Spring Boot from writing request bodies containing emails/passwords into application logs.
- Prevent backends, reverse proxies, or authorized TLS-terminating appliances from seeing plaintext.
- Remove unneeded PII columns from JSON/CSV payloads.
- Ensure exports, snapshots, backups, or caches have proper retention.
- Stop authorized administrators from reading the database.
- Prevent a compromised service from accessing data after decryption.
- Protect downloaded/copied data held by external recipients.
- Prevent URL exposure/logging if URLs carry sensitive tokens.

Hence **defense in depth** is essential: TLS for channels, authorization for access, minimization for content, secure logging, encryption at rest, retention, and monitoring.

### 2.3. Encryption in Transit vs. Encryption at Rest

| Perspective | In Transit | At Rest |
| --- | --- | --- |
| Target | Data moving between endpoints | Data stored in DBs, files, objects, disks, backups |
| Common mechanisms | TLS/HTTPS, mTLS, or protocol-equivalent secure transport | Disk/storage/database encryption, application-level encryption |
| Primary defense | Wire eavesdropping/tampering and peer authentication | Unauthorized access to stored copies per threat model |
| Does not protect | Plaintext at endpoints, invalid user permissions | Plaintext during processing, unencrypted network transfers |
| Relationship | Data fetched from storage is encrypted before transmission | Received data is often stored again, requiring storage protection |

A database with disk encryption can still return results over plaintext connections; an API using HTTPS can still write full responses to unprotected files.

### 2.4. TLS to the Gateway Does Not Mean End-to-End Encryption

**TLS termination** at a proxy means the proxy is authorized to decrypt requests for routing/inspection. If proxy → backend also uses TLS, there are **two separate TLS channels**, not one continuous TLS session from browser to backend.

**End-to-end encryption (E2EE)** in standard usage means content is decrypted only at endpoints intentionally granted content access, while transport intermediaries lack decryption capability. TLS across proxies/terminators **does not automatically create E2EE**.

### 2.5. "Trusted Internal Networks" Still Require Evaluation

Some internal links may be network-segmented and protected, yet:

- Containers/workloads can be compromised.
- A host or network appliance can observe traffic.
- A hop may cross VPC/region/account/provider boundaries.
- APMs/service meshes/gateways can create copies.
- A debug endpoint or plaintext port may be left open accidentally.

Do not assume private network = no protection needed. Select controls based on **data classification, threat model, hop trustworthiness, and architecture**, and verify actual enforcement.

## 3. TLS, HTTPS, mTLS, and Protocols at Other Layers

### 3.1. What Is TLS?

**Transport Layer Security (TLS)** is a family of cryptographic protocols establishing secure channels between endpoints. The protocol handles session negotiation, conditional authentication, key derivation, and record transmission protected by authenticated encryption.

For new systems, prefer **TLS 1.3** where components support it; **TLS 1.2** may be used with appropriate cipher suites and current policies. Avoid legacy versions that no longer meet security requirements. Final configurations must reflect **actual libraries, platforms, proxies, clients, and organizational standards**.

### 3.2. HTTPS Is Not a Separate Encryption Protocol

HTTPS is **HTTP running inside a TLS-secured channel** (or for HTTP/3, using QUIC with integrated TLS 1.3 security setup). It protects requests/responses over that channel.

Notes:

- `https://` is a necessary scheme condition, yet **insufficient to conclude hostname/certificate verification is properly enforced**.
- HTTP/2 commonly uses TLS on public sites; HTTP/3 runs over QUIC with different transport security mechanics than TCP + TLS.
- `wss://` runs WebSockets over TLS; `ws://` transmits plaintext unless protected at another verified layer.
- gRPC can run over HTTP/2 and TLS/mTLS, yet **gRPC is not secure by default simply because of its protocol name**.
- TCP or message brokers have platform-specific TLS modes requiring server authentication config.

### 3.3. Server-Authenticated TLS and Mutual TLS

**Server-authenticated TLS**: client verifies the server certificate and identity; server usually does not demand a client certificate. Typical end-user HTTPS belongs here.

**Mutual TLS (mTLS)**: both sides verify each other's certificates against trust mechanisms, giving the server TLS-layer authentication of the client's identity.

| Property | Server-Auth TLS | mTLS |
| --- | --- | --- |
| Encrypts channel | Yes, if connected and configured properly | Yes, if connected and configured properly |
| Client verifies server | Yes | Yes |
| Server verifies client certificate | Optional | Yes |
| Decides record-level authorization | No | No |
| Suited for | Browsers/servers, outbound APIs, many DB clients | Service-to-service, workloads/partners with managed PKI |
| Requires managing | Server cert and trust | Cert/trust/identity lifecycles on both sides |

mTLS provides **authentication**, not **authorization**. An mTLS-authenticated `reporting-job` service does not automatically earn `SELECT *` on the student table or rights to alter retention policies.

### 3.4. Other Encryption Protocols

Some systems also use SSH/SFTP, IPsec/VPN, QUIC, or message-layer security. Each has distinct key models, authentication, trust, and protection scope. Never assume "we have a VPN" resolves workload identity/authz, and never use plain FTP/Telnet for sensitive data.

An organization may combine network-layer protection (e.g., IPsec) with application TLS; understand **who decrypts where** and any bypass paths.

## 4. TLS Handshake: Understanding What Is Actually Verified

### 4.1. Conceptual Diagram

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello: versions, ciphers, key share, SNI where applicable
    S-->>C: ServerHello: selected params, key share
    S-->>C: Certificate and handshake authentication (in applicable TLS)
    C->>C: Validate chain, trust, validity and hostname
    C-->>S: Handshake completion
    C->>S: Encrypted HTTP/application data
    S-->>C: Authenticated encrypted response
```

This diagram is **simplified**, not a complete packet trace of TLS 1.2/1.3; several handshake messages in TLS 1.3 are encrypted, TLS 1.2 differs in details, and mTLS additionally exchanges client certificates.

### 4.2. What Does an X.509 Certificate Certify?

A server certificate typically contains:

- Public key.
- Subject/SAN (Subject Alternative Name) representing valid DNS names/IPs.
- Issuer/chain leading to a trust anchor.
- Validity period `notBefore/notAfter`.
- Key usage/extended key usage and required extensions.
- Signatures from CAs/intermediates vouching for certificates in the chain.

The client validates the trust chain and **endpoint hostname**. A valid certificate for `api.example.test` is not valid for `db.internal.example.test`. Never replace hostname validation with "this cert seems to belong to the same company."

### 4.3. Truststore and Keystore

| Component | Contents | Example |
| --- | --- | --- |
| **Keystore/key material** | Local endpoint's certificate and private key when proving identity | Server TLS certificate + private key |
| **Truststore/trust anchors** | Trusted CAs/certs used to verify peers | Internal CA for mTLS/DB |
| **Certificate chain** | Leaf and intermediate certificates (per config) | Server sends needed chain so client can build trust path |
| **Private key** | Secret proving identity ownership | Never commit to repos, logs, or tickets |
| **CA private key** | Signing key issuing certificates | Special protection and tightly restricted access |

Never place server private keys into **every client's truststore**. Standard clients need only trust material (appropriate public certificates). When enabling mTLS, the client also needs **its own** identity/key material to prove identity.

### 4.4. Hostname Verification Must Not Be Disabled

Anti-pattern:

```text
trustAllCertificates = true
verifyHostname = false
ignoreCertificateErrors = true
```

These settings turn a trust/certificate error into exposure to an impostor peer. Never use them in production just to "make it connect," even if the connection still reports TLS enabled.

### 4.5. SNI, Hostnames, and Metadata Beyond Content

TLS protects application data but does not guarantee **hiding all metadata**. Depending on TLS version, DNS, proxies, QUIC, and available features, observers may still infer:

- Destination IP/endpoint.
- Timing, sizes, and traffic volumes.
- Portions of handshake info, potentially including SNI in standard configurations.
- Domain via DNS if lookups are not separately protected.

Features like Encrypted ClientHello (ECH) depend on support/deployment; never assume they are always active. Never promise TLS hides "who is communicating with whom."

### 4.6. Session Resumption and Forward Secrecy

Modern TLS uses key exchanges producing fresh session keys and supporting forward secrecy in proper configurations, limiting the impact of long-term private key compromise on past traffic. Session resumption settings, ticket keys, and key lifecycles still affect the threat model. Do not treat the label "TLS 1.3" as an absolute guarantee for all captured traffic.

## 5. TLS 1.2, TLS 1.3, and Configuration Policies

### 5.1. Versions

| Version | Usage Guidance |
| --- | --- |
| SSL 2.0/3.0 | Do not use for new designs |
| TLS 1.0/1.1 | Avoid; fails modern requirements across many systems |
| TLS 1.2 | Acceptable with suitable cipher suites and implementations |
| TLS 1.3 | Preferred where compatible; modern handshake and cipher suites |

Avoid prescribing one fixed cipher list "for every machine," as support and policies vary by runtime and compliance requirements. **Never auto-enable fallback to legacy protocols** for unmanaged clients when data and risks disallow it; establish a proper compatibility migration plan.

### 5.2. Authenticated Encryption

Modern AEAD modes like AES-GCM and ChaCha20-Poly1305 protect both confidentiality and integrity of TLS data per protocol design. Never build custom crypto protocols by doing "AES then append a hash" without specialist engineering.

Specific algorithms and supported versions must follow **cryptographic policies, library capabilities, and endpoints**; this lesson does not replace your organization's security baseline.

### 5.3. Do Not Confuse Minimum Version with Negotiated Version

A client permitting TLS 1.2+ may negotiate TLS 1.3 with a supporting server. When auditing, record:

- Negotiated session protocol.
- Cipher suite.
- Certificate chain and hostname verification result.
- Tested endpoint/route.
- Where proxy termination occurs.
- Whether upstream links are independently encrypted.

**Checking only a "TLS enabled" flag does not prove every session/hop uses strong settings.**

### 5.4. TLS 1.3 0-RTT and Replay

Some HTTP/3 or TLS 1.3 setups support early data (0-RTT) to reduce latency. 0-RTT carries **replay risk** for non-idempotent operations; never let requests like grade edits, certificate issuance, money transfers, or data deletions execute as fresh actions based solely on early data without proper replay protection.

Do not assume all servers enable 0-RTT. When using it, verify product behavior, method semantics, and anti-replay policies.

### 5.5. Cipher and Certificate Lifecycles

A baseline should cover:

- Allowed TLS versions.
- Valid algorithms/ciphers.
- Certificate key sizes and algorithms policy.
- Chains and trust anchors.
- Mandatory hostname validation.
- How certificates are generated, stored, rotated, revoked, and renewed.
- Client certificate policy for mTLS.
- Expiring certificate alerting.
- Post-deploy verification and rollback when misconfigured.

## 6. Inventorying Data Flows Before Configuring

### 6.1. Every Data Flow Edge Is a Boundary to Verify

```mermaid
flowchart LR
    B["Browser/mobile"]
    CDN["CDN / public edge"]
    LB["Load balancer / ingress"]
    APP["Spring Boot services"]
    DB[("PostgreSQL")]
    KAFKA[("Event broker")]
    OBJ[("Object storage")]
    VENDOR["Partner API"]
    LOG[("Logging/APM collector")]
    B -->|"HTTPS"| CDN
    CDN -->|"TLS upstream (verify)"| LB
    LB -->|"TLS/mTLS upstream"| APP
    APP -->|"TLS + peer verification"| DB
    APP -->|"Broker TLS/mTLS"| KAFKA
    APP -->|"HTTPS"| OBJ
    APP -->|"HTTPS or mTLS"| VENDOR
    APP -->|"Secure telemetry transport"| LOG
```

The diagram shows an **illustrative target architecture**, not proof existing hops are protected. Between nodes there may be proxies, sidecars, NATs, cross-region links, or same-host plaintext hops. Trace the actual path.

### 6.2. Minimal Data Flow Inventory

| Field | Question to Answer |
| --- | --- |
| `flow_ref` | Does the inspected transit path have a stable ID? |
| `source_identity` / `destination_identity` | Which two endpoints are communicating? |
| `source_component` / `destination_component` | Browser, service, broker, DB, storage, vendor? |
| `data_categories` | Grades, contacts, documents, secrets, log metadata? |
| `classification` | Which label applies to payloads and metadata? |
| `purpose_id` | Why must it be transmitted? |
| `network_boundary` | Internet, account, cluster, region, VPC, host? |
| `transport_protocol` | HTTPS, JDBC/TLS, Kafka SSL, mTLS, SSH... |
| `tls_termination_points` | Which endpoint actually decrypts? |
| `peer_validation` | Who verifies whose hostname/cert/identity? |
| `authentication_authorization` | What rights does the user/workload hold on the resource? |
| `allowed_fields` | Which data fields are permitted for transmission? |
| `copies_logs` | Do proxies/caches/APMs persist new copies? |
| `key_cert_owner` | Who manages certificates and lifecycles? |
| `verification_evidence` | Which actual path was tested? |

This inventory **identifies needs and evidence**; it is not directly deployable TLS configuration.

### 6.3. Data Flow YAML Example

```yaml
transport_protection_flow:
  flow_ref: assessment-api-to-grade-db
  source_ref: assessment-service-prod
  destination_ref: grade-postgres-prod
  data_categories:
    - learner_reference
    - assessment_results
  classification: CONFIDENTIAL
  purpose_id: persist_and_query_grades
  intended_protocol: postgresql_over_tls
  peer_authentication:
    server_certificate_chain: REQUIRED
    server_hostname_validation: REQUIRED
    client_certificate: OPTIONAL_IF_DB_POLICY_ALLOWS
  permitted_actions:
    - query_authorized_grades
    - persist_approved_results
  permitted_scope:
    tenants: server_authorized
    fields: contract_defined
  prohibited_patterns:
    - disable_certificate_verification
    - plaintext_fallback
    - log_database_credentials
    - export_raw_data_without_purpose
  review_triggers:
    - db_endpoint_changed
    - certificate_or_ca_rotated
    - runtime_or_driver_upgraded
    - data_classification_changed
```

Names and policies are illustrative. If the DB demands mTLS, `client_certificate` becomes mandatory; if connecting through a pooler instead of directly to the DB, inspect **both client → pooler and pooler → DB**.

### 6.4. Which Data Needs Transmission?

Encryption does not replace **column selection** or **processing minimization**. A reporting API only needs:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedCount": 138
}
```

Never add `learner_email`, `phone`, `identity_document_ref`, or raw submissions just because TLS is present. **Encryption protects the channel; minimization protects both channel and endpoints by cutting data at the source.**

## 7. Trust Boundaries, TLS Termination, and Re-Encryption

### 7.1. Three Common Patterns

```mermaid
flowchart TD
    subgraph A["Pattern A: edge TLS, upstream HTTP"]
      A1["Client"] -->|"TLS"| A2["Gateway: decrypt"]
      A2 -->|"HTTP plaintext"| A3["Backend"]
    end
    subgraph B["Pattern B: TLS re-encryption"]
      B1["Client"] -->|"TLS 1"| B2["Gateway: decrypt / validate"]
      B2 -->|"TLS 2"| B3["Backend: decrypt"]
    end
    subgraph C["Pattern C: passthrough"]
      C1["Client"] -->|"TLS session passes through proxy"| C2["L4 proxy"]
      C2 -->|"Protected TLS bytes"| C3["Backend: decrypt"]
    end
```

Choose a pattern based on routing, observability, security, and performance needs. **Pattern A** has a plaintext hop that may or may not be acceptable depending on policy/threat model; for sensitive data and shared networks, assess carefully. **Pattern B** requires certificate verification on both channels. **Pattern C** eliminates decryption at the proxy, though L7 features must be handled at the backend or elsewhere.

### 7.2. Ingress and Reverse Proxies

For `browser → ingress`:

- Valid certificate for the public hostname.
- Disallow policy-violating client downgrades.
- Redirect HTTP → HTTPS where suitable, avoiding initial HTTP transmission of sensitive data.
- Enable HSTS for governed domains with a rollout plan.
- Protect cookies and session tokens.
- Ensure proxies do not log request bodies/Authorization headers unnecessarily.

For `ingress → Spring Boot`:

- Choose TLS/mTLS per threat model and policy.
- Verify upstream certificate/identity (not just `https` scheme).
- Restrict network paths and ingress identity.
- Never leave direct HTTP endpoints exposed outside designed boundaries.

### 7.3. Proxy HTTPS → HTTP Is Not Fixed by HSTS Alone

HSTS instructs **browsers** to use HTTPS for a host; it does not dictate that reverse proxies use TLS to upstream backends. Never equate HSTS with "end-to-end TLS."

### 7.4. X-Forwarded-Proto and Trusting Proxy Headers

When TLS terminates at a proxy, Spring Boot may receive HTTP and need to know the original request was HTTPS to build proper redirects/links/cookies. Headers like `Forwarded` or `X-Forwarded-Proto` serve this role, yet **must never be trusted from external clients directly**.

Ensure you:

1. Accept forwarded headers only from trusted proxies.
2. Strip or overwrite untrusted headers at ingress.
3. Configure frameworks appropriately for deployment.
4. Never treat caller-controlled headers as proof of a secure upstream connection.

### 7.5. CDNs and Origins

An HTTPS site may be served by a CDN, while CDN → origin runs HTTP or skips origin certificate verification. For sensitive data:

- Check the CDN's origin mode and scheme.
- Enable TLS to origin and **verify** certs/hostnames where supported.
- Protect the origin against direct paths bypassing mandatory controls.
- Never cache personalized responses in shared public caches.
- Configure appropriate cache keys and response headers.
- Prevent CDN/access logs from recording signed URLs or credentials broadly.

TLS to origin does not guarantee CDN caches target the right audience, yet it is a vital condition for transit protection.

### 7.6. Service Meshes and Sidecars

In a service mesh, sidecars may establish mTLS with other sidecars while application → sidecar uses a local connection. Therefore:

- Determine the actual encryption boundary.
- Verify workload identities, trust domains, and `STRICT` mTLS policy or equivalent.
- Ensure no bypass paths exist via other ports/protocols.
- Check for plaintext exposure on hosts, proxy buffers, logs, and debug tools.
- Govern proxy certificate lifecycles and rotation.

Never conclude "mesh mTLS enabled" = all traffic and data are secure; app authz and data scoping remain essential.

## 8. Certificates, CAs, and Key Lifecycles

### 8.1. Certificate Lifecycle as an Operational Process

```mermaid
flowchart LR
    REQ["Request identity / cert issuance"]
    VERIFY["Validate name, owner, purpose"]
    ISSUE["Issue from trusted CA"]
    STORE["Protect private key and chain"]
    DEPLOY["Deploy to endpoint"]
    TEST["Verify trust/hostname/handshake"]
    MON["Monitor expiry and anomalies"]
    ROT["Renew/rotate with overlap"]
    RET["Retire/revoke old identity"]
    REQ --> VERIFY --> ISSUE --> STORE --> DEPLOY --> TEST --> MON --> ROT --> RET
```

Clear owners and accountability are required for certificates, truststores, intermediate chains, reload/restart semantics, and failure recovery.

### 8.2. Public CA vs. Private CA

| Type | Typical Fit | What to Govern |
| --- | --- | --- |
| Public CA | Public HTTPS websites/apps | DNS names, issuance, renewal, public trust |
| Private/internal CA | Internal workloads/mTLS | Trust distribution, CA protection, issuance policies |
| Managed service certificate | Cloud load balancers or managed services | Ownership, validation, rotation/renewal status |

Avoid self-signed leaf certificates paired with `trust-all` in production. If using self-signed or private trust in testing/special environments, **pin/trust explicitly** and manage the lifecycle.

### 8.3. Private Key Management

- Never commit private keys to Git.
- Never paste PEM private keys into logs, tickets, or chats.
- Restrict read permissions on keystores/secret volumes.
- Use secret managers/KMS/HSMs suited to scale and policy.
- Never share a single server private key across all environments.
- Maintain rotation schedules and key-compromise response runbooks.
- Purge unneeded keys from backups, artifacts, and CI caches per retention.

**Key management** differs from transport policy: knowing "TLS is running" is insufficient if private keys are widely copied.

### 8.4. Expired Certificates or Hostname Mismatches

With properly validating clients, expired, untrusted, or SAN-mismatched certificates must cause connections to **fail**, barring rare policy-approved, custom-designed exceptions. During an outage:

1. Check hostname and trust roots.
2. Check chain/intermediates/cert expiration.
3. Check system clocks and the certificate actually served.
4. Check whether proxies/ingress routes serve the right cert.
5. Renew/rotate per procedure; update valid trust if the CA changed.

**Never fix outages by turning off hostname verification or accepting all certificates.**

### 8.5. Certificate Revocation Must Not Be Assumed Instantaneous

CRL, OCSP, short certificate lifetimes, and trust updates behave differently across clients/libraries, networks, and policies. Some clients soft-fail or cache aggressively; never claim **revoking a cert at the CA = every client stops trusting it immediately**. On private key compromise, inspect cert usage points, rotate, and apply appropriate blocking/mitigation controls.

## 9. Spring Boot: Enabling Server TLS

### 9.1. Server Certificates and Private Keys

If Spring Boot receives TLS directly from clients/proxies, the server needs a hostname-matched certificate and protected private key. One illustrative approach uses PKCS#12:

```yaml
# Illustrative application.yml for Spring Boot embedded HTTPS server.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/learning-server.p12"
    key-store-type: PKCS12
    key-store-password: "${TLS_KEYSTORE_PASSWORD}"
    enabled-protocols:
      - TLSv1.3
      - TLSv1.2
```

Notes:

- `TLS_KEYSTORE_PASSWORD` is injected via secret management or authorized configuration mechanisms; never hardcode in Git.
- Keystore files must be securely mounted with minimal service read permissions.
- Certificates must include SANs matching the hostnames clients/backends connect to.
- Spring Boot, JDK, and embedded server versions must actually support the requested protocols/ciphers.
- Behind reverse proxies, verify which TLS port is the **backend port** and who validates certificates.
- Test **real hostnames and entrypoints**, not just whether a port is open.

Some deployments use Spring Boot SSL bundles or terminate TLS at ingress/service meshes; this example is not the sole approach and must adapt to your version.

### 9.2. Running Spring Boot Behind a Reverse Proxy

Two cases:

1. **Gateway terminates TLS, Spring Boot receives HTTP**: protects client→gateway only. Assess the upstream hop against threat models, network boundaries, and policies.
2. **Gateway terminates and re-encrypts TLS to Spring Boot**: configure backend server SSL, ensure gateway trusts the right CA, validate hostnames, and block direct HTTP bypass paths.

Never conclude a Spring Boot config lacking `server.ssl` is broken if TLS is fully handled by sidecars/ingress **and** internal hops are properly designed/protected. Nor assume all hops are secure merely because the public URL uses HTTPS.

### 9.3. Enabling Client Certificate Authentication for mTLS Servers

For connections where policy requires mTLS, conceptual config:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/service-server.p12"
    key-store-type: PKCS12
    key-store-password: "${SERVER_TLS_KEYSTORE_PASSWORD}"
    trust-store: "file:/run/secrets/approved-client-ca.p12"
    trust-store-type: PKCS12
    trust-store-password: "${SERVER_TLS_TRUSTSTORE_PASSWORD}"
    client-auth: need
```

`client-auth: need` enforces client certificates at the TLS layer in suitable server configs. **It does not grant business authorization**: the server must map and verify certificate identities from trusted sources against service/purpose/action/data scope, avoiding "any cert from a broad CA gets admin rights."

When mTLS terminates at a gateway or mesh, the application receives identity via trusted communication channels and enforces policy. Never trust `X-Client-Cert` or `X-Authenticated-User` headers sent directly by internet clients.

### 9.4. HTTP → HTTPS Redirects and HSTS

When managing public websites, configure reverse proxies/web layers:

- Redirect HTTP to HTTPS per rollout plan.
- Enable HSTS after confirming all scoped endpoints/subdomains support HTTPS.
- Set cookie flags `Secure`, `HttpOnly`, and `SameSite` suitable for flows.

HSTS `includeSubDomains` or preload affects all subdomains and is hard to roll back; never enable them just to "boost security" without an inventory. Redirects also do not retroactively encrypt request bodies **already sent in plaintext**; for sensitive requests, clients must invoke HTTPS upfront.

### 9.5. Avoid Exposing Secrets Through Configuration Debugging

Management endpoints or startup logs may expose configuration properties. Even though Spring Boot masks some values, do not assume all properties/filenames/keys are safe to expose. Restrict actuator/config endpoints by authorization, and avoid printing keystore passwords, private keys, or tokens into logs.

## 10. Java HTTP Clients: Server Validation Is a Default to Preserve

### 10.1. Java HttpClient Example

```java
package com.example.learning.integration;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CourseCatalogClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchCatalog() throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://catalog-api.example.test/public/api/courses"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Catalog API unavailable, status=" + response.statusCode());
        }
        return response.body();
    }
}
```

`example.test` is a placeholder domain. Java HttpClient enforces TLS/trust/hostname verification per runtime and config unless **altered by the application or environment**. The example attaches no tokens and does not log response bodies. When APIs carry sensitive data, add authentication/authorization, schema validation, and processing purpose checks.

### 10.2. Never Turn HTTPS Failures into HTTP Fallbacks

Anti-pattern:

```text
try https://partner-api...
if certificate_error:
    retry http://partner-api...
```

Certificate errors signal trust/identity issues requiring resolution. Falling back to HTTP can expose data and mask misconfigurations or MITM attacks. For flows mandating TLS, design **fail closed** with safe error reporting.

### 10.3. Custom Truststores

When calling internal services using a private CA, a truststore for that exact CA/chain may be needed, distributed via secret/config management. Avoid:

- Loading arbitrary certs sent by clients into truststores.
- Trusting full keystores holding unneeded private keys.
- Adding ownerless wildcard trusts.
- Switching `https` to `http` when an environment lacks a CA.
- Logging raw certificate private keys or OAuth tokens in debug output.

Centralize custom `SSLContext`/trust manager configs with review and hostname tests. **Never write an `X509TrustManager` that always succeeds** to bypass handshake errors.

### 10.4. Redirects, Proxies, and Alternate Hosts

A client calling an HTTPS URL might get redirected to another host or HTTP. Control:

1. Which redirects are allowed.
2. Whether Authorization/cookies are forwarded to new hosts.
3. Whether destinations sit on allowlists with valid TLS.
4. Potential SSRF/egress risks to unapproved endpoints.

In the Java snippet above, redirects are disabled so callers decide explicitly. This is illustrative, not a universal ban on redirects.

### 10.5. mTLS Clients

If a server requires client certificates, the Java client needs **client identity key material** and a truststore verifying the server. Having `client_certificate` alone is insufficient; the server must still:

- Verify certificate chain and identity.
- Map identity → service principal.
- Check action, resource, tenant, and purpose.
- Audit requests by workload identity and token expiry.

Never share one client key across all services when architecture permits separating identities.

## 11. PostgreSQL/JDBC: Encrypting and Verifying Database Endpoints

### 11.1. Database Connections Are Also a Transit Hop

An app may serve HTTPS to clients while speaking plaintext to PostgreSQL. For grades, emails, reference tokens, or sensitive data, inspect **client → DB** or **client → connection pooler → DB**.

Example PostgreSQL JDBC URL:

```properties
spring.datasource.url=jdbc:postgresql://grades-db.internal.example.test:5432/learning?sslmode=verify-full
spring.datasource.username=${APP_DB_USER}
spring.datasource.password=${APP_DB_PASSWORD}
```

With the PostgreSQL JDBC driver, `sslmode=verify-full` enforces TLS alongside CA and hostname verification per driver semantics. Ensure trust roots/CAs are properly configured, the DB server presents a certificate with matching SANs, and other client flags do not override checks.

### 11.2. Comparing Verification Levels

| Connection Type | Risk |
| --- | --- |
| Plaintext/`sslmode=disable` | No TLS on DB hop |
| TLS without peer check | Encrypts to an unverified endpoint |
| TLS checking CA without hostname | May accept a valid cert issued for another host |
| TLS checking CA + hostname | Stronger assurance of server identity per trust policy |
| mTLS + DB authorization | Adds client identity, yet DB grants and row/field scope remain required |

Exact option values depend on driver and version. Never document `sslmode=require` as equivalent to `verify-full` across all stacks.

### 11.3. Connection Pools and Sidecars

Suppose Spring Boot → PgBouncer uses TLS, while PgBouncer → PostgreSQL runs plaintext. Clients using `verify-full` verify only the pooler, **proving nothing about the hop behind it**. Inspect:

- Pooler inbound TLS.
- Outbound TLS and certificate verification to DB.
- Role mapping and secret handling.
- Logs/stats free of excessive sensitive queries or parameters.
- Pooler admin/monitoring paths.

Similarly, TLS to a data proxy does not guarantee proxy → backend is encrypted.

### 11.4. Encryption Does Not Replace Least-Privilege DB Grants

A principal connecting over TLS with `SELECT` on all records can still lawfully pull excess data. Restrict scope via DB permissions/views/row filtering and application authorization—not TLS alone.

### 11.5. Illustrative SQL Querying Minimal Data

```sql
SELECT
    course_id,
    COUNT(DISTINCT learner_ref) AS completed_count
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND completed = TRUE
  AND finalized = TRUE
GROUP BY course_id;
```

TLS protects the query and response over the wire; SQL reduces data crossing the wire and stored at consumers. `tenant_id` must come from a verified server context, not arbitrary caller input.

## 12. Kafka, Message Brokers, Redis, and Cache Connections

### 12.1. Message Brokers Also Process Sensitive Data

A `course_completed` event may hold `learner_ref`, grades, or personal metadata. Brokers use TLS/mTLS per product; verify:

- Producer → broker.
- Broker → broker (if multi-node cluster).
- Broker → consumer.
- Connector → external sink.
- Admin APIs, schema registries, dead-letter/retry pipelines.

Do not mark "Kafka TLS enabled" while ignoring plaintext connectors or broker replication.

### 12.2. Spring Kafka Client TLS Example

```yaml
spring:
  kafka:
    bootstrap-servers: "broker1.internal.example.test:9093"
    properties:
      security.protocol: SSL
      ssl.truststore.type: PKCS12
      ssl.truststore.location: /run/secrets/kafka-trust.p12
      ssl.truststore.password: "${KAFKA_TRUSTSTORE_PASSWORD}"
      ssl.endpoint.identification.algorithm: https
```

This is a **conceptual configuration example**, needing adjustment for Spring Boot/Kafka client versions and property binding. Some systems use `SASL_SSL` with separate auth mechanisms, mTLS client keystores, or custom `SslEngineFactory`/PEMs. Verify options bind properly in live environments and test hostnames.

### 12.3. SASL Does Not Automatically Mean Encryption

SASL is an authentication mechanism; depending on protocol and mode, it may pair with TLS. In Kafka:

- `SSL`: TLS transport, optional client auth.
- `SASL_SSL`: SASL authentication over TLS.
- `SASL_PLAINTEXT`: no TLS transport.

Never choose `SASL_PLAINTEXT` for sensitive data simply because username/password exist; credentials and payloads need transit protection.

### 12.4. Redis/Cache

A Redis server may expose TLS via its secure endpoint (e.g., `rediss://` for supporting clients) or a proxy/mesh hop. Inspect:

- Real TLS, chain, and server identity verification.
- Authentication/ACL/command scopes.
- TTLs and personal data caching.
- Whether parallel plaintext endpoints remain open.
- Cache backups and replication encryption.

**TLS does not make caches valid long-term data stores**: retention, eviction, backups, and read permissions remain separate concerns.

### 12.5. Dead-Letter Queues and Replays

A consumer sending failed events to a DLQ over TLS yet leaving raw PII payloads in the DLQ indefinitely remains risky. Review transport, data minimization, and retention across all destinations, including retries, observability, and test consumers.

## 13. Object Storage, Third-Party APIs, and Data Exports

### 13.1. Protecting Both Uploads and Downloads

A certificate platform may include paths:

- Spring Boot → object storage: upload PDF.
- Browser → signed URL/CDN: download PDF.
- Image/PDF preview service → object storage.
- Cross-region backups/replication.
- Partner API receiving exports.

Each hop must be assessed on its own TLS/transport mechanics. An HTTPS upload does not prove no public object URL exists elsewhere; an HTTPS download does not prove the recipient **is authorized to view** the content.

### 13.2. Signed URLs

Signed/presigned URLs typically act as scoped, time-bound bearer capabilities: anyone holding the URL can use it lacking additional bindings. TLS:

- Protects the URL on its **respective connection hops**.
- Does not stop users from forwarding the URL.
- Does not stop query tokens from hitting application logs/analytics/referrers if misconfigured.
- Does not stop downloaded files from being saved/forwarded.
- Does not revoke URLs early or purge objects at the origin.

Therefore enforce appropriate TTLs, action scopes, delivery destinations, token handling, auditing, and retention. Never log raw signed URLs.

### 13.3. Egress Policies and Permitted Destinations

Successfully encrypting to `https://attacker.example.test` does not legitimize the request. If a service able to read records sends raw data to arbitrary destinations, TLS can **shield exfiltration itself** from network observers.

Policies require:

- Destination allowlists/approved partner endpoints.
- Authenticated peer/hostname validation.
- Minimal data categories and output contracts.
- Export permissions and business purposes.
- HTTP redirect checks and DNS/egress constraints where needed.
- Metadata audit logs and retention.

### 13.4. Vendor TLS Termination and Onward Transfers

When data flows to a SaaS/processor:

1. Identify the vendor endpoint and trusted certificates.
2. Check authentication/authorization and API scopes.
3. Determine whether the vendor forwards to subprocessors or other systems per contract/basis.
4. Assess storage locations/copies/retention, not just transit.
5. Check how the vendor logs access/headers.

Transport security is part of **third-party data handling**, not complete proof of privacy compliance.

### 13.5. Connections to Backups and Replicas

A snapshot encrypted at rest may still be copied over an unprotected transport protocol. For backup/restore, assess **content transit, control plane paths, service accounts, decryption points, and replication hops**. Restore rights can grant broader data access than the app itself; TLS does not replace least privilege or retention.

## 14. Authentication, Authorization, and mTLS Identity

### 14.1. A Secure Channel Differs from Business Permissions

A workload with a valid certificate only proves it owns a PKI-issued identity under trust policy. To read `assessment_results`, the server still must evaluate:

```text
verified_service_identity
  + approved_purpose
  + requested_action (READ/EXPORT/UPDATE)
  + resource classification
  + tenant/course/record/field scope
  + context (environment, time, request)
  = application authorization decision
```

If an internal CA issues certs to many services, never grant all services under that CA DB superuser access just because mTLS handshakes succeed.

### 14.2. Session Cookies, Bearer Tokens, and OAuth

Bearer tokens sent over HTTPS reduce wire interception risk, yet:

- Tokens leaked in JS/logs/repos remain exploitable.
- Tokens do not automatically enforce minimal scopes.
- A token may be replayed while valid lacking extra bindings.
- Refresh tokens or API keys have separate lifecycles/rotation.

Pair TLS with token audiences, scopes, expiry, issuer validation, access policies, and secure storage. Avoid sending tokens in URL queries when better options exist; limit leakage in referrers/logs/browser histories.

### 14.3. mTLS and Tokens Are Not Mutually Exclusive

mTLS can authenticate services/workloads, while application tokens or ABAC policies specify users and request scopes. Both layers serve distinct goals. If using token binding/holder-of-key or sender-constrained tokens, verify system support and validation logic rather than assuming every bearer token is bound to the mTLS session.

### 14.4. Certificate Identity Mapping

Avoid:

```text
if certificate_is_trusted_by_any_internal_ca:
    authorize_admin = true
```

Use controlled mappings from certificate/workload identity to principal, then enforce action/resource policies. Service identities must be governed when workloads are retired, cross environments, end their purpose, or rotate certificates.

### 14.5. A TLS Connection Does Not Mean the Entire Flow Is Authorized

For a reporting service request:

1. Sidecar authenticates workload certificate.
2. API gateway validates token/audience or trusted metadata.
3. Service policy checks `purpose=completion_summary_reporting`.
4. Repository selects only permitted rows/columns.
5. Response contains only required figures.
6. Logs avoid copying sensitive information.

Each step is a separate layer; skip step 4, and mTLS will not stop `SELECT *`.

## 15. Browser/Mobile: Redirects, Cookies, and Mixed Content

### 15.1. Mixed Content

An HTTPS page loading scripts or form actions over HTTP introduces risks even though the top-level page uses TLS. Modern browsers block or upgrade many mixed content types, yet never rely solely on the browser as your control.

Audit:

- Scripts, CSS, images, videos, and iframes.
- Form submission actions.
- API/XHR/fetch/WebSocket endpoints.
- Service workers and third-party SDKs.
- Configuration-generated URLs.

In web applications, avoid sensitive HTTP resources and never send session tokens to plaintext endpoints.

### 15.2. HSTS Is Not Authorization

HSTS instructs browsers to prefer HTTPS per host policy. It does not protect:

- Backend SQL/queries to databases.
- Gateway → service HTTP hops.
- Service account credentials.
- Misconfigured public access on object storage.
- Application XSS/CSRF/IDOR bugs.

Scope HSTS after auditing subdomains and establishing a rollback plan matching browser caching behavior.

### 15.3. Cookies

| Attribute | Role |
| --- | --- |
| `Secure` | Cookie transmitted only over secure transport per browser model |
| `HttpOnly` | Reduces JS access to cookies; does not stop all XSS |
| `SameSite` | Controls certain cross-site cookie sends; helps mitigate CSRF |
| `Domain/Path` | Limits cookie transmission scope; design to prevent over-sharing |

TLS does not replace CSRF protection, session management, token rotation, or user authorization controls.

### 15.4. Mobile Apps

Mobile applications must:

- Validate TLS server certificates and hostnames using proper truststores.
- Never ship certificate-bypass debug flags to production.
- Limit sensitive data in requests/responses and on devices.
- Consider pinning where threat models and rotation strategies permit.
- Inspect backend redirects/proxies and client-side session/key storage.

Certificate pinning can detect unexpected trust changes, yet carries outage risks if certs/CAs rotate unprepared; never treat pinning as universally mandatory for every app.

### 15.5. Testing Proxies and TLS Interception

In authorized test environments, a TLS-intercepting proxy helps QA inspect requests. It is **designed to decrypt**, so payloads and credentials inside proxy logs require the same protection and retention policies as source data.

Never let test interception CA certs become trusted in production uncontrolled.

## 16. Data Minimization, Classification, and Endpoint Security

### 16.1. TLS Does Not Shrink Transmitted Data Volume

Suppose an HTTPS endpoint returns:

```json
{
  "learnerRef": "L-101",
  "courseId": "C-07",
  "completed": true,
  "personalEmail": "learner@example.test",
  "phone": "TEST-ONLY",
  "identityDocumentRef": "PRIVATE-DOC-001",
  "supportNotes": "PRIVATE-TEST-DATA"
}
```

If the consumer needs only `completed` and `courseId`, including email/phone/documents **is not justified by TLS**. Excess data ends up in clients, browser dev tools, API gateways, caches, or post-decryption telemetry.

### 16.2. Minimizing Each Transit Flow

| Flow | Required Data | Should Not Be Sent Automatically |
| --- | --- | --- |
| Public course catalog | Approved public course names, schedules, descriptions | Student profiles, internal notes |
| Learner dashboard | That student's own progress | Other classes' grades/accounts |
| Reporting aggregate | Course/period/count | Emails, phones, verification records |
| Support diagnosis | Request ref, safe error codes, status | Passwords, raw tokens, full request bodies |
| Security audit | Actor/action/resource/time/outcome | Raw payloads or secrets unless separately justified |
| Backup/restore metadata | Snapshot ref, scope, policy, status | Entire plaintext database pasted in tickets |
| Certificate verification | Attributes needed for cert validation | Full out-of-purpose profile |

### 16.3. Sensitive Data at Termination Points

When TLS terminates:

- Web servers/ingress can see requests.
- Applications can parse JSON/files.
- Reverse proxies can buffer bodies.
- Traces can record headers/URIs.
- APM agents can capture query/response attributes.

**Transit encryption protects hops between endpoints**, not erasing plaintext from buffers/memory at processing points. Govern log retention, proxy buffers, core dumps, temporary files, and debug access commensurate with classification.

### 16.4. Privacy-Preserving Observability

Instead of logging request bodies:

```json
{
  "eventType": "outbound_tls_request",
  "flowRef": "assessment-service-to-grade-db",
  "destinationRef": "grade-db-prod",
  "tlsPolicyRef": "internal-confidential-flow-v2",
  "peerValidation": "PASSED",
  "connectionOutcome": "SUCCESS",
  "observedAt": "2026-11-30T04:00:00Z"
}
```

This event is **illustrative**; it does not assert backends natively emit `peerValidation`. When collecting such telemetry, use trusted sources and never assume success on one connection proves all subsequent routes/connections pass. Never log raw URLs carrying query tokens, private keys, passwords, or assignment submissions.

### 16.5. Encryption and Retention Are Independent Controls

Data encrypted in transit may still need deletion once its purpose expires. Encryption does not replace deletion, anonymization, label updates, or copy management. Once data is downloaded by a partner over HTTPS, that copy holds its own lifecycle potentially beyond direct control.

## 17. Testing TLS: Verifying Each Hop

### 17.1. Testing a Public Hostname

In authorized environments and domains:

```bash
# Never use -k or --insecure.
curl --verbose --fail --proto '=https' \
  --tlsv1.2 https://api.example.test/health
```

Command is illustrative. curl's `--tlsv1.2` sets a **minimum version** per curl semantics, not proving exact TLS 1.2 negotiation; TLS 1.3 may be chosen. Inspect protocol output, certificate validation, hostname, and HTTP response. Never send real sensitive data in connectivity test commands.

To inspect a TLS server's cert/trust using OpenSSL within authorized scope:

```bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
```

Do not treat `CONNECTED` alone as full proof if chain/hostname errors appear or if different routes/CDN edges serve different certs. Options and support vary by OpenSSL version; live clients may use distinct truststores/hostname policies.

### 17.2. Testing DB Connections with Real Drivers

Pinging port `5432` is insufficient. You must:

1. Use the exact JDBC driver and URL the application uses.
2. Verify mandatory TLS policies, trust roots, and hostnames.
3. Prove wrong certificates/wrong hostnames are rejected.
4. Test DB proxies/poolers and downstream hops independently.
5. Confirm service accounts retain only required query privileges.

Server metrics showing TLS sessions can corroborate checks, provided you confirm it matches the **exact job/route session under test**.

### 17.3. Testing mTLS

Minimum matrix:

| Client | TLS Certificate | Scope/Service Identity | Expectation |
| --- | --- | --- | --- |
| Approved workload | Valid with matching identity | Matching purpose/action | Handshake succeeds; valid action permitted |
| Approved workload | Valid | Out-of-scope action | Handshake may succeed; API must deny |
| Unknown client | Missing cert when mTLS required | Unverified | Handshake rejected |
| Unknown client | Cert signed by untrusted CA | Invalid | Handshake rejected |
| Valid cert client | Cert expired/revoked per policy | Fails trust | Rejected per designed verification mechanism |
| Other actor using old cert | Identity/cert no longer valid | Role revoked | No access to prohibited data |

**Never place real production CA certs or private keys** inside unprotected test fixtures.

### 17.4. Checking for Unintended Plaintext Hops

With system consent and within authorized scope, use proxy/mesh/network configs and traffic-level observation to check:

- Do parallel plaintext HTTP listeners exist?
- Do upstream configs contain `http://` URLs?
- Are TLS hops terminated without re-encryption?
- Are broker replication or DB pooler connections plaintext?
- Are internal debug endpoints exposed bypassing ingress?
- Does the load balancer enable "disable origin TLS certificate verification"?

Avoid capturing sensitive payloads from production networks just to verify TLS parameters. Test connections and negotiated-protocol telemetry usually suffice without capturing personal data packets.

### 17.5. Negative Tests Must Fail Closed

Scenarios to run in authorized environments:

- Expired certificate.
- SAN/hostname mismatch.
- Untrusted root CA.
- Server offering only legacy protocols outside policy.
- Server demanding client certs while client supplies none.
- Proxy attempting to downgrade upstream HTTPS to HTTP when blocked by policy.
- Request redirecting to HTTP or unapproved hosts.
- Mis-rotated truststore / incomplete certificate chain.

Expected behavior: **never silently skip peer verification or fall back to plaintext**. Emit safe configuration errors and alerts; never log credentials or raw payloads in exceptions.

### 17.6. Positive Tests Are Equally Important

After tightening protections, verify:

- Valid web/mobile users can still log in and download authorized documents.
- Approved services continue communicating over mTLS.
- PostgreSQL queries within valid tenant/field scopes succeed.
- Event pipelines continue producing/consuming expected events.
- Certificate rotations avoid unplanned outages.
- Partner integrations use exact hosts/trust and transfer only permitted data.

Negative tests alone while business workflows break do not constitute a complete rollout.

## 18. Observability, Evidence, and Transport Monitoring

### 18.1. Useful Metrics

| Metric/Signal | Purpose | Blind Spots |
| --- | --- | --- |
| `tls_handshake_failures` | Detect protocol/cert errors | Failures may come from legacy clients or attacks; classify causes |
| `certificate_days_to_expiry` | Proactive renewal | May monitor only one endpoint/CDN edge |
| `minimum_tls_version_policy_coverage` | Policy enforcement scope | Does not prove negotiated versions per route |
| `hostname_validation_enforced` | Ensure peer identity | Must be verified at real clients/runtimes |
| `plaintext_listener_count` | Catch bypass paths | Inventory may be incomplete |
| `mtls_active_workloads` | Track service identity coverage | Does not replace authorization audits |
| `tls_upstream_verification_failures` | Catch proxy→backend trust failures | Says nothing about app logs/copies |
| `unexpected_http_redirects` | Detect downgrades/unsafe redirects | HTTP 301 alone may not leak if no data was sent |
| `cert_rotation_overdue` | Key/cert hygiene | Does not reveal whether cert was compromised |
| `unprotected_data_flows` | Prioritize fixes by label | Depends on accurate data flow inventory |
| `tls_config_drift` | Detect out-of-band config changes | Source of truth may be stale/missing |

### 18.2. Evidence Must Describe the Exact Hop

```yaml
transport_verification_evidence:
  flow_ref: assessment-api-to-grade-db
  check_ref: TLS-CHECK-2026-017
  source_ref: assessment-service-prod
  destination_ref: grade-postgres-prod
  route_version_ref: grade-db-route-v4
  tested_at: "2026-11-30T06:00:00Z"
  protocol_result: "TLS_NEGOTIATED"
  peer_identity_result: "HOSTNAME_AND_TRUST_PASSED"
  application_action_result: "AUTHORIZED_QUERY_SUCCEEDED"
  invalid_peer_negative_test: "REJECTED_IN_APPROVED_TEST"
  downstream_hop_ref: none
  data_categories: [assessment_results]
  evidence_access: restricted
  next_review_trigger: certificate_or_route_change
```

This is sample evidence, not auto-generated from JDBC. If a pooler sits in between, `downstream_hop_ref` cannot be `none`; add separate verification results for pooler→DB. Audit records require trusted sources, restricted read access, and dedicated retention.

### 18.3. Do Not Record Raw TLS Session Secrets

Certain debug setups generate SSL session key logs or packet captures to decrypt traffic during investigations. These files compromise captured traffic confidentiality and **must be protected as highly sensitive data, tightly restricted, and purged per procedure**. Never place them in CI artifacts or public tickets.

### 18.4. Expiring Certificate Alerts

Certificate governance should:

1. Track which domain/service/owner uses each certificate.
2. Monitor leaf, intermediate, and CA expirations.
3. Renew/deploy ahead of expiry with rollback support.
4. Verify servers actually present the new cert.
5. Handle unexpected expirations or CA changes.

Do not merely send an email and assume certificates rotate automatically.

## 19. Common Misconceptions and Anti-Patterns

| Anti-Pattern | Problem | Proper Design |
| --- | --- | --- |
| "Site has HTTPS so the whole system is encrypted" | Unchecked ingress→app, app→DB, brokers, vendors | Inventory and verify every hop |
| "Internal links do not need TLS" | Networks/hosts/workloads may be observed or compromised | Assess threat model, policy, and network boundaries |
| `verify=false` or `trustAll` | Encrypting to unverified peers | Fix CA chains/hostnames/truststores properly |
| Cert valid for a different host | Allows identity confusion | Hostname/SAN verification |
| Check CA trust only, skip hostname | Valid cert under same CA doesn't prove exact server | Enforce both CA + hostname checks |
| Store certificates and private keys in Git | Private keys leaked and stuck in history | Secret management and rotation |
| Share one key across environments | Expands blast radius on compromise | Separate identities and key lifecycles |
| Gateway terminates TLS then plain HTTP upstream unchecked | Plaintext hop exposed | Re-encrypt or apply justified isolated controls |
| Internal CA mTLS cert = admin | Authentication mistaken for authorization | Mapped identity + action/resource policy |
| VPN eliminates need for service authn/authz | VPN covers network layer only | Identity, TLS, and least privilege by risk |
| Enabling HSTS protects the DB | HSTS instructs browsers only | Configure TLS per downstream client |
| HTTPS justifies returning full entities | Minimization and authorization ignored | Output schema/field/row contracts |
| HTTPS to arbitrary URLs | Enables encrypted exfiltration | Egress allowlists/purpose/export approvals |
| CDN HTTPS only on client side | CDN→origin may be insecure | Origin TLS and peer verification |
| Mesh mTLS yet bypass ports exist | Not all traffic flows through mesh | Network policies/traffic routing verification |
| SASL without TLS | Credentials/payloads exposed | `SASL_SSL` or suitable transport protection |
| Treating PostgreSQL `sslmode=require` as full identity | Driver-dependent; may skip hostname checks | Driver `verify-full`/trust semantics |
| Deleting old certs without checking active clients | Causes outages | Overlapping rotation, observability, and rollbacks |
| Logging signed URLs/cookies/Authorization | Creates copies of credentials | Safe structured logging |
| TLS 1.3 means zero replay risk | Enabled 0-RTT allows replay | Block/control early data on sensitive actions |
| TLS encryption means data is erased | Data remains at endpoints/copies | Separate retention and data lineage |
| Testing only successful handshakes | Peer may be wrong, policy missing | Negative tests for trust, hostname, and scope |
| Testing only one public hostname | Misses internal APIs/DR/staging/vendors | Flow inventory and path-by-path testing |

### 19.1. "Encrypted" Must Answer "Encrypted Between What and What?"

A sound audit statement:

> "The channel from `assessment-service` to `grades-db` uses TLS with chain and hostname verification in the JDBC client, tested against the live endpoint at this configuration version."

An insufficient statement:

> "Encryption is enabled on the system."

Precision affects reviews, incident response, and finding exposure paths.

### 19.2. Strong Ciphers Do Not Fix Broken Trust

Even modern AEAD ciphers cannot stop an active MITM presenting a certificate accepted via `trust-all`. The attacker simply acts as the real TLS endpoint, decrypts, and relays data. Thus **peer authentication** and **certificate validation** must be tested independently from protocols/ciphers.

### 19.3. Do Not Rely Blindly on Cloud Console Checkboxes

Flags like "Require TLS" may:

- Apply to frontends but not upstreams.
- Apply to one listener while leaving another port open.
- Exclude broker-to-broker traffic.
- Omit client hostname verification.
- Miss DR regions/backups.

State conclusions strictly for paths verified via configuration and real tests.

## 20. Rotation, Expiration, and Certificate Incidents

### 20.1. Ordered Rotation Plan

For server certificates:

1. Inventory hostnames, routes, owners, trust anchors, and clients.
2. Generate/obtain new certificates with matching SANs/usage.
3. Secure new private keys via secret management.
4. Update servers/ingress per deployment plan.
5. Verify clients over real connection paths.
6. Monitor handshake errors, latency, and authentication failures.
7. Retire old keys/certs only after transition criteria pass.
8. Dispose of legacy key copies per lifecycle.

Never hardcode certificate fingerprints in clients without a rotation plan if using certificate pinning.

### 20.2. Switching Private CAs or Trust Anchors

More complex because both servers and clients may need updates. An **overlap period trusting both approved old and new CAs** may be required to avoid downtime, keeping time/scope bounded and retiring the old CA afterward. Never add broad new CAs lacking identity governance just to "keep connections working."

### 20.3. When a Private Key Is Suspected Compromised

Prioritize:

- Identifying affected keys, certs, hostnames, and endpoints.
- Halting further key use per incident procedure.
- Reissuing/replacing certificates and keys; updating trust/revocation appropriately.
- Searching for copies in repos, CI, secret volumes, backups, and logs.
- Assessing potential impersonation or traffic interception within evidenced bounds.
- Reviewing root causes, owners, permissions, key distribution, and monitoring.

**Private key exposure does not prove all past TLS sessions were decrypted**, particularly with forward-secrecy key exchanges, yet remains a severe incident. Never paste private keys or decrypted packet captures into broad incident channels.

### 20.4. Outages Caused by Expired Certificates

A common failure: renewal succeeded in the secret store, yet ingress still serves the old cert because it didn't reload. Check:

1. Actual certificate served by SNI/host.
2. Intermediate chain completeness.
3. Routes across every edge/region.
4. Refresh/reload triggers and pod rollouts.
5. Keep hostname verification intact; never ask clients to disable it.
6. Improve expiry alerts and rotation tests to prevent recurrence.

### 20.5. Ownerless mTLS API Services

When a workload is decommissioned, certificates and trust/role grants may linger. Reviewers must close the lifecycle:

- Deactivate/revoke certificates where appropriate.
- Remove the identity from authorization policies.
- Restrict service accounts/cloud trusts.
- Confirm no active sessions or alternate credentials persist.
- Dispose of generated data, logs, and exports per retention.

## 21. Reference Architecture by Data Label

### 21.1. Principle of "Right Protection Per Flow"

Not all flows carry identical data. A public catalog site carries different risks than an identity-verification upload. Profiles may define:

| Flow Type | Example | Technical Conditions to Review |
| --- | --- | --- |
| Public browsing | Public course catalog | HTTPS, certificates, HSTS/cookies per flow |
| Authenticated app | Student dashboard | HTTPS, session protection, resource authorization |
| Confidential service→DB | Grades and contacts | TLS peer verification, DB least privilege, scoped queries |
| Restricted document transfer | Verification records | TLS/mTLS or design-equivalent, recipient identity, minimal file scope |
| Service-to-service event | Completion event | TLS/mTLS or suitable broker protocol, ACL/topic scope, no excess raw PII |
| Security audit transport | Security events | Authenticated secure transport, log minimization, and integrity |
| Backup/DR transfer | Backups or snapshots | Secure transport, backup access/restore policies, retention |
| Third-party report | Aggregated partner CSV | Peer-verified HTTPS/TLS + contract/recipient/export controls |

Rows represent **directional baselines**, not replacing specific system policies, compliance levels, or threat models.

### 21.2. Encryption Cannot Fix Wrong Permissions

Sending a `RESTRICTED` asset over mTLS to a `support-debug` workload remains a violation if that workload lacks the purpose/permission to process it. Worse, mTLS can create false confidence leading teams to omit field-level ACLs.

Conversely, valid public endpoints still need HTTPS to protect integrity, prevent content tampering, and help users reach the authentic page even when content is non-confidential.

### 21.3. Multi-Tenant Isolation

TLS between clients and APIs does not inherently separate tenant A from B. Query scoping, token audiences, app policies, and DB authorization must prevent cross-tenant leaks. mTLS workload identity proves which service is calling, yet requests carrying user context must still check tenant/record bounds.

### 21.4. Permissions for Proxies and Certificate Management

Individuals authorized to:

- Edit TLS termination rules.
- Disable certificate validation.
- Read private keys.
- Create interception CAs.
- Change CDN origins or routes.
- Download full proxy logs.

can all impact channel confidentiality or integrity. These require **privileged access reviews**, owners, and commensurate auditing even without a role named `ADMIN`.

## 22. Case Study: Securing Transit Paths for an Online Learning Platform

### 22.1. Data Inventory and Business Purposes

The platform holds data products:

| Dataset | Content | Illustrative Label | Purpose |
| --- | --- | --- | --- |
| `public_course_catalog` | Approved enrollment info | PUBLIC | Learners discovering courses |
| `learner_profiles` | Emails and contact details | CONFIDENTIAL | Account management, authorized communications |
| `assessment_results` | Grades and completion states | CONFIDENTIAL | Grading/displaying results |
| `verification_documents` | Identity verification files | RESTRICTED | Dedicated verification workflow |
| `support_tickets` | Support threads/screenshots | Potentially CONFIDENTIAL | Resolving support issues |
| `security_audit` | Actor, event, action, outcome | Per audit policy | Monitoring/investigations |
| `completion_summary` | Completion counts by course/term | Depends on audience and granularity | Business reporting |

### 22.2. Current-State Diagram to Remediate

```mermaid
flowchart LR
    U["Browser"]
    EDGE["Public edge/CDN"]
    IN["Ingress"]
    API["Spring Boot"]
    PG[("PostgreSQL grades")]
    B[("Message broker")]
    STORE[("Certificate bucket")]
    LOG[("Logs/APM")]
    U -->|"HTTPS verified"| EDGE
    EDGE -->|"HTTPS configured"| IN
    IN -->|"HTTP old setting"| API
    API -->|"TLS without hostname check"| PG
    API -->|"Plaintext listener"| B
    API -->|"HTTPS"| STORE
    API -->|"Logs include request body"| LOG
```

This diagram shows a **simulated training scenario**, not an incident observed in a specific live system.

### 22.3. Defining Target Protections

| Hop | Target | How to Verify |
| --- | --- | --- |
| Browser → CDN | Valid HTTPS cert/hostname | Browser/curl tests on public hostname |
| CDN → ingress | TLS to origin if required; peer checks | Provider config + endpoint verification |
| Ingress → Spring Boot | Upstream TLS/mTLS per policy; restrict alternate HTTP paths | Ingress config, backend handshake, and bypass tests |
| Spring Boot → PostgreSQL | TLS verifying CA + hostname | JDBC configs / negative cert tests |
| Producer/consumer → broker | Appropriate TLS/mTLS or `SASL_SSL` | Client/broker listeners, auth, and negative tests |
| Spring Boot → object store | HTTPS, right identity and action | SDK/client configs, upload/download fixtures |
| Browser → signed certificate URL | HTTPS, TTL/link scope | Anonymous/recipient policy tests |
| Service → logs/APM | Secure transport, minimal logs | Transport configs + canary no-PII tests |

### 22.4. Risk-Ordered Transition

1. **Inventory:** clarify all listeners, URLs/proxies, principals, and data categories.
2. **Contain:** if sensitive data or keys are actively leaking, execute incident response.
3. **Trust/PKI:** issue server/mesh/broker certs, establish CA trust and rotation plans.
4. **Upstream:** migrate ingress→backend to policy-compliant protected channels, verifying server identity.
5. **DB:** enforce TLS verification in JDBC and DB/poolers, eliminating `trustAll`.
6. **Broker/cache:** protect client/broker/broker-to-broker/connector flows.
7. **Third-party:** enforce approved endpoints, TLS identity verification, and minimal export contracts.
8. **Observability:** purge raw credentials/bodies from logs/APMs, safeguard session evidence.
9. **Verification:** integrate tests and alerts for certs, trust, and plaintext fallbacks.
10. **Lifecycle:** govern secrets/certs, backups, tests, rotation, and data retention.

Do not flip "enable TLS everywhere" in one shot ignoring mTLS identities and client trust; test compatibility and maintain controlled rollbacks **that never revert to trust-all/plaintext on sensitive flows**.

### 22.5. Student Grade-Viewing Flow

```mermaid
sequenceDiagram
    participant U as Learner browser
    participant I as Ingress/API gateway
    participant A as Grade Spring Boot
    participant D as PostgreSQL
    U->>I: HTTPS GET /me/grades + authenticated session
    I->>A: Verified upstream TLS/mTLS
    A->>A: Verify identity + tenant/ownership + purpose
    A->>D: TLS with CA/hostname verification, scoped SELECT
    D-->>A: Only authorized grade fields
    A-->>I: Minimal grade DTO
    I-->>U: HTTPS protected response
```

**All four elements** must hold: channel, identity, record-level authorization, and output schema. If the first three hold yet SQL pulls every column and logs raw entities, exposure risk remains.

### 22.6. Reporting Service Flow

The goal is completion counts by course/term. Illustrative query:

```sql
SELECT course_id,
       COUNT(DISTINCT learner_ref) AS completed_count
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND completed = TRUE
  AND finalized = TRUE
GROUP BY course_id;
```

The job uses verified JDBC/TLS, narrow DB role/view scope, and sends only aggregates over HTTPS to authorized dashboard recipients. Never pass emails/source records to the dashboard "for completeness" just because encryption is used.

### 22.7. Illustrative Post-Remediation Summary

```yaml
data_flow_verification_summary:
  scope_ref: learning-platform-prod-tls-review
  verified_flows:
    - browser_to_edge
    - edge_to_ingress
    - ingress_to_grade_api
    - grade_api_to_postgres
    - completion_producer_to_broker
    - report_service_to_partner_api
  tests:
    hostname_mismatch_rejected: true
    missing_client_cert_rejected_for_mtls: true
    plaintext_fallback_rejected_on_sensitive_routes: true
    approved_workloads_functional: true
    sensitive_payload_absent_from_general_logs: true
  result: VERIFIED_IN_TESTED_SCOPE
  unresolved:
    - review_separate_backup_replication_route
```

This is a **simulated result**, not real test logs. `VERIFIED_IN_TESTED_SCOPE` does not mean every transit path is safe; unreviewed backup replication must retain an owner/next action.

### 22.8. Lessons Learned

- Public HTTPS protects only the initial hop of the diagram.
- DB certificate verification is as important as turning on TLS.
- mTLS service identity does not replace tenant/field authorization.
- Each data product transmits only required columns and records.
- Proxies, logs, CDN caches, exports, and backups need dedicated controls.
- Tests must follow each actual route, including negative cases and post-rotation.

## 23. Reverse Proxies and Infrastructure-as-Code

### 23.1. Illustrative NGINX TLS Frontend and Re-Encryption

A reverse proxy can accept HTTPS from clients and use TLS to call backends. **Abbreviated** example:

```nginx
server {
    listen 443 ssl;
    server_name learning.example.test;

    ssl_certificate /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /api/ {
        proxy_pass https://grade-api.internal.example.test:8443;
        proxy_ssl_server_name on;
        proxy_ssl_name grade-api.internal.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/approved-upstream-ca.pem;

        proxy_set_header Host grade-api.internal.example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

This is a **learning sample**, not a production-complete NGINX config. Real deployments require verifying versions/cipher suites, chain trust, timeouts, Host headers per app routing, trusted forwarded headers/real IP configs, buffer/log policies, upstream health, mTLS client certs if required by backends, and unlisted routes. Private keys must hold tight permissions and stay out of repos or public configs.

### 23.2. Why `proxy_ssl_verify on` Matters

Changing `proxy_pass http://...` to `proxy_pass https://...` is insufficient if NGINX does not verify the upstream certificate per policy. `proxy_ssl_server_name` and `proxy_ssl_name` specify the expected hostname during connection/verification as appropriate. Trust the right CA, verify backend certs, and **run a wrong-hostname negative test** to prove the config is actually enforced.

### 23.3. Parallel HTTP Listeners

If a proxy still listens on port 80, enforce clear rules:

- Redirect exact hosts/routes for legitimate traffic.
- Never accept and process sensitive requests over HTTP.
- Never let HTTP routes bypass authn/authz.
- Block direct access to backend plaintext ports via network policies.

Redirects can steer browsers to HTTPS, yet **data sent in plaintext prior to the redirect cannot be retroactively encrypted**.

### 23.4. IaC Controls

In Terraform/Helm/Kubernetes manifests or equivalents, check:

- Which listeners mandate TLS.
- Origin protocols and peer verification.
- Whether secret/cert references have owners/lifecycles.
- Which environments enable `allow-insecure`.
- Whether policies/ports changed outside change review.
- Whether CI/tests use real credentials.
- Whether staging endpoints with production copies run over HTTP/publicly.

Policy-as-code and linters catch drift, without replacing **actual-handshake verification** or business controls.

### 23.5. Do Not Confuse Network Encryption with Zero Plaintext

When ingress and application share a host, loopback HTTP, Unix sockets, or shared memory may be present. Describe this accurately in the threat model: **plaintext still exists in processes/buffers**, even though cross-host traffic uses TLS. If content is `RESTRICTED` and demands stricter endpoint protection, inspect process isolation, system access, logs, dumps, and sidecar permissions.

## 24. Responsible TLS Change Review Workflow

### 24.1. Review Triggers

- Changing hostnames, endpoints, URL schemes, or DNS.
- Enabling a new CDN, API gateway, load balancer, or service mesh.
- Changing truststores/CAs, certificate issuance, and rotation.
- Upgrading JDK, Spring Boot, client drivers, OpenSSL, or proxies.
- Changing brokers, PostgreSQL poolers, or object storage endpoints.
- Adding a data flow to a partner/vendor.
- Changing the classification of data crossing a channel.
- Switching identity mechanisms from mTLS to bearer tokens or vice versa.
- Adding debug tooling, TLS interception, or traffic capture.
- Detecting `allow-insecure`, plaintext fallbacks, or expired certs.
- Changing networks/namespaces/regions or exposing internal ports.

### 24.2. Sample Review Form

```yaml
transport_change_review:
  change_ref: TLS-CHANGE-2026-042
  flow_ref: assessment-api-to-grade-db
  source_owner_ref: assessment-service-owner
  destination_owner_ref: grade-db-owner
  classification: CONFIDENTIAL
  purpose_id: persist_and_query_grades
  prior_route_ref: grade-db-route-v3
  proposed_route_ref: grade-db-route-v4
  transport_mode: TLS_WITH_SERVER_IDENTITY_VERIFICATION
  hostname_validation: REQUIRED
  trust_policy_ref: approved-db-ca-roots-v2
  minimum_protocol_policy_ref: organization-tls-baseline
  credentials_policy_ref: restricted-db-credentials
  data_contract_ref: authorized-grade-access-v2
  evidence_expected:
    - positive_client_connection
    - invalid_hostname_negative_test
    - invalid_trust_negative_test
    - query_scope_verification
    - rollback_readiness
  approval_state: PENDING_TECHNICAL_REVIEW
```

Reviews require owners and accurate scope; fields in this template **do not enforce policies by themselves**. Never store passwords or private keys inside review form fields.

### 24.3. Approve, Deploy, and Verify Are Three Distinct States

```text
REVIEW_REQUESTED
  -> APPROVED_FOR_CHANGE
  -> DEPLOYING
  -> VERIFYING_EACH_HOP
  -> VERIFIED_COMPLETE

VERIFYING_EACH_HOP
  -> PARTIAL_VERIFICATION
  -> REPAIR_OR_ROLLBACK
  -> VERIFYING_EACH_HOP
```

A successful deployment does not prove new certificates are served across all edges or that live clients properly verify hostnames.

### 24.4. Rollbacks Must Not Break Security Baselines

If enabling mTLS breaks a valid job lacking a truststore, rolling back to `http://` or `trustAll` in production "just to keep running" can trigger a data incident. Maintain policy-compliant recovery options: fix trust material, verify identities, use protected fallback paths, or pause the flow when fail-closed is mandatory.

### 24.5. Changing Data Scope Can Change Protection Requirements

An API previously returning a public catalog is updated to return student emails over the same route. Although TLS didn't change, **data classification, authorization, logging, caching, and retention reviews** must be re-run. Never assume the existing protocol sufficiently protects the new purpose.

## 25. Incident Response: TLS Failures or Transport Downgrades

### 25.1. Scenario A — Expired Database Certificate

Spring Boot starts throwing handshake failures and the grading job cannot write results. Steps:

1. Identify the endpoint/certificate actually being served.
2. Check expiry, CA chain, hostname, and system clock.
3. Renew/deploy certificate properly without disabling verification.
4. Check DB poolers/replicas and connection pools.
5. Reconnect/test with live clients.
6. Inspect failed requests, queues/retries, and business correctness to prevent duplicates.

Never log full SQL params or student submissions into debug logs while troubleshooting TLS errors.

### 25.2. Scenario B — Ingress Accidentally Connects to Backend Over HTTP

An IaC change switches `proxy_pass` to HTTP while the backend port remains open. Remediation:

- Cut or restrict the plaintext route under controlled procedures.
- Re-encrypt per policy and enable upstream cert verification.
- Determine how long the misconfiguration persisted and which flows/labels were affected.
- Assess risk using network topology, logs, access evidence, and observability; **do not conclude data was definitely read** solely because plaintext was enabled.
- Add negative tests/policy guardrails to prevent config drift.

### 25.3. Scenario C — Developer Disables Certificate Validation

A client broke after a CA change; a developer added trust-all logic to restore service. Impact:

- Client can complete handshakes with wrong endpoints.
- MITM or malicious proxies can read/modify data.
- `TLS connected` stops proving identity.

Remediation: remove the bypass, fix truststore and server cert/hostname, audit code and all environments sharing the library, and add negative tests rejecting invalid certs. If interception is suspected, open an incident assessment.

### 25.4. Scenario D — Workload mTLS Certificate Compromised

Steps:

- Identify the workload/identity and impersonation window.
- Rotate keys/certs and update trust/revocation accordingly.
- Check audits, key storage locations, and other workloads sharing the key.
- Narrow roles/data scopes; do not just swap certs while keeping broad permissions.
- Inspect active sessions and provider semantics.
- Assess potentially accessed/copied data without asserting claims lacking evidence.

### 25.5. Scenario E — TLS Inspection Proxy Logs PII

A QA tool was accidentally enabled in production, logging decrypted HTTP bodies containing grades and verification documents. Even though browser→proxy used HTTPS, sensitive content was duplicated at the termination point. Response:

1. Restrict or stop unauthorized capture.
2. Preserve investigative evidence without creating broad new copies.
3. Inventory capture files/logs/snapshots and who holds read permissions.
4. Classify, assess impact, and evaluate notification/legal obligations.
5. Execute retention/deletion once eligible and check copies.
6. Fix QA/observability configs and verify with a canary that bodies are no longer logged.

### 25.6. Table Distinguishing Finding Certainty

| Statement | What Supports the Conclusion? |
| --- | --- |
| "Flow can transmit plaintext" | Config/routing has an unencrypted hop |
| "Client accepts untrusted certs" | Negative test proves bypass |
| "Traffic traversed that route" | Scoped network/connection logs |
| "Sensitive data appeared in captures" | Authorized, minimal evidence inspection |
| "Read or downloaded by external party" | Requires separate proof; never assume automatically |
| "Safely remediated" | Fixed config, retested, root cause resolved, copies and residual limits addressed |

During incidents, distinguish clearly **what is verified** from **what remains unknown**; never make absolute claims from a single checkbox or absence of logs.

## 26. Performance, Availability, and Architectural Decisions

### 26.1. TLS Has Overhead, So Measure Properly

TLS consumes CPU for cryptography, handshakes, and session state. In modern systems, overhead is mitigated by optimized libraries, connection reuse/pooling, and TLS 1.3; real impact varies with traffic, request rates, payload sizes, and hardware.

Never disable TLS on a sensitive hop based on an assumption that "TLS is slow"—measure:

- Handshakes/sec and handshake latency.
- Connection reuse/keep-alive rates.
- CPU and latency before/after enabling.
- Proper session resumption/ticket handling.
- Number of proxy/mesh hops.
- Queue timeouts or connection pool limits.

### 26.2. TLS Does Not Guarantee Availability

Expired certificates, wrong truststores, or CA outages cause channels to fail closed by design. Address this with **lifecycle governance and alerting**, never by disabling validation to prevent downtime. Availability measures include automated renewal, clear ownership, staged rollouts, policy-compliant redundant certs/endpoints, and controlled rollbacks.

### 26.3. Operational Overhead of mTLS

Beyond encryption, mTLS requires:

- Workload identity provisioning.
- Certificate issuance, rotation, and trust distribution.
- Service identity policies.
- Alerts for expired/revoked credentials.
- Debugging procedures without exposing keys.

Weigh service-authentication benefits against operational cost and threat models; **never share one mTLS identity across all workloads** merely to cut management effort.

### 26.4. Connection Reuse Does Not Skip Initial Checks

A connection pool reuses channels that already passed TLS handshake/peer validation per library semantics. Still check:

- Do newly opened channels post-rotation use updated trust?
- Can hosts/proxies change behind a pool?
- How are idle sessions and credential revocations handled?
- If TLS fails, does connection fallback accept plaintext?

Never use "the pool already opened" as an excuse to skip certificate checks on new connections.

## 27. Frequently Asked Questions

**Q1. The website shows a padlock icon; do we still need to inspect backend TLS?**

Yes. The browser padlock reflects only the connection to the endpoint the browser talks to. Inspect CDN→origin, ingress→Spring Boot, service→DB, brokers, storage, and vendors per your architecture.

**Q2. Does mTLS eliminate the need for OAuth or API authorization?**

Not by default. mTLS authenticates transport-layer identity; APIs still must verify actor, purpose, action, tenant, row/field scope, and export rights. When combining mTLS and tokens, design each layer's role clearly.

**Q3. Does encrypting data with AES before sending replace TLS?**

Not necessarily. App-level encryption protects payloads at one layer, yet integrity, key exchange, replay, identity, metadata, and implementation bugs remain. Standard TLS protects the channel; if intermediary-independent content encryption is needed, use reviewed end-to-end/message security rather than ad-hoc combinations.

**Q4. Why avoid `curl -k` in production health checks?**

`-k` disables curl certificate verification, meaning "HTTP 200" does not prove authentic server identity. Secure health checks verify chains/hostnames against trust policies.

**Q5. What if TLS is enabled but a certificate expires?**

Check clocks/chains/routes, renew the cert, and verify endpoints. Never enable `trust-all` to bypass errors. During outages, follow approved recovery procedures and review impacts on queued events/retries.

**Q6. Can HTTP be left unencrypted between two containers on the same node?**

Depends on threat model, policy, and architecture. Never assume co-location automatically makes it valid or invalid; evaluate process/host isolation, security boundaries, plaintext buffers, and data sensitivity. If policy mandates TLS, protect that hop or use an approved architectural equivalent.

**Q7. Is PostgreSQL `sslmode=require` identical to `verify-full`?**

Do not treat them as identical. `verify-full` enforces certificate chain and hostname verification per pgJDBC semantics; other modes may skip full verification. Check exact JDBC driver/version documentation.

**Q8. If a service authenticates to a broker with SASL, is data encrypted?**

Not necessarily. In Kafka, `SASL_PLAINTEXT` uses no TLS transport, whereas `SASL_SSL` pairs authentication with TLS. Inspect broker listeners and producer/consumer/inter-broker/connector paths.

**Q9. Can HSTS replace TLS to the origin?**

No. HSTS is strictly a browser host policy; it does not encrypt reverse proxy→origin.

**Q10. Does TLS stop personal data from hitting logs?**

No. Proxies, applications, or APMs at termination points see plaintext and can log it. Enforce log minimization, access controls, and retention.

**Q11. If object storage uses encryption at rest, are HTTP uploads safe?**

At-rest encryption does not protect bytes in transit. Use secure transport to verified endpoints with proper authentication and policies; never push sensitive raw data over unprotected HTTP.

**Q12. Does a signed URL over TLS ensure only the intended recipient can download?**

Not automatically. Anyone holding the URL before expiry can forward it lacking extra identity binding. TLS protects connection hops only; enforce audiences, TTLs, actions, and token hygiene.

**Q13. With mTLS between sidecars, is application→sidecar encrypted?**

Do not assume so automatically. Service meshes encrypt between sidecars, while app→sidecar is a distinct hop. Identify boundaries and govern host/process isolation, routing, and bypass risks.

**Q14. Why can an HTTPS report still violate minimization?**

Because the report may include emails, phones, and records unnecessary for the purpose. Encryption does not remove excess data once the client receives it.

**Q15. If a server's private key leaks, is all historical TLS traffic decrypted?**

You cannot conclude that from key exposure alone. Forward secrecy, key exchanges, session tickets, captured traffic, and live configs determine actual impact. Still treat key compromise as a severe incident requiring investigation and rotation.

**Q16. Should every mobile app implement certificate pinning?**

Not as a blanket rule. Pinning helps under specific threat models yet raises outage risk during cert/CA rotations; maintain backup pins and recovery mechanisms if adopted.

**Q17. Should we log TLS handshakes alongside full requests for debugging?**

Not by default. Typically log only protocol, peer validation outcome, route, request reference, and sanitized error codes. Full bodies, tokens, or session key logs require special permissions and retention if legitimately needed.

**Q18. When a client doesn't support modern TLS, can we enable legacy protocols on all endpoints?**

Never enable system-wide fallbacks lightly. Assess compatibility, data sensitivity, client upgrade paths or isolated gateways, and formal risk exceptions where applicable.

## 28. Practical Exercise and Acceptance Testing

An online training platform uses browsers, mobile apps, CDNs, ingress, Spring Boot, PostgreSQL behind a connection pooler, Kafka, Redis, object storage, search, APM, backups, CI/CD, and partner systems. Datasets include `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets`, and `completion_summary`.

### 28.1. Analysis Tasks

1. Distinguish TLS confidentiality/integrity/peer authentication from application authorization.
2. Diagram browser→CDN→ingress→service→DB marking all TLS termination points.
3. Identify which hops remain plaintext if ingress re-encryption is off.
4. Explain why browser HTTPS does not prove JDBC is encrypted.
5. Build a data flow inventory for assignment submissions and certificates, including labels/purposes/owners.
6. Identify fields in completion reports that must be omitted even over TLS.
7. Compare server-auth TLS and mTLS regarding client identity verification.
8. Explain certificate chains, SANs, trust anchors, and hostname validation.
9. Plan remediation when a server cert is valid yet the hostname mismatches.
10. Design a Spring Boot truststore connecting to an internal private CA without `trust-all`.
11. Write illustrative Spring Boot HTTPS server YAML referencing secrets without hardcoded passwords.
12. Add `client-auth: need` for an mTLS route and explain why authz remains necessary.
13. Evaluate PostgreSQL `sslmode=verify-full` and risks of using `sslmode=require` alone.
14. Design tests covering JDBC client→pooler and pooler→DB independently.
15. Explain the differences between Kafka `SSL`, `SASL_SSL`, and `SASL_PLAINTEXT`.
16. Inventory TLS across producers, consumers, broker replication, schema registry, and DLQ connectors.
17. Detail how to secure Redis without turning caches into infinite PII stores.
18. Explain why HSTS fails to protect internal service hops.
19. Design reverse-proxy TLS re-encryption with upstream peer verification.
20. Propose a private CA rotation plan for multi-client mTLS workloads.
21. Design negative tests: untrusted root, expired cert, and hostname mismatch.
22. Design negative tests: plaintext fallback and HTTP endpoint redirects.
23. State the risks if a client enables certificate `trust-all` to resolve a production outage.
24. Explain how an HTTPS request can still write raw emails to APM logs.
25. Design a safe audit event describing TLS status without request bodies/tokens.
26. Describe how to verify signed URLs do not enter logs or third-party analytics.
27. Explain why encrypted exfiltration to an unapproved host remains a data breach.
28. Plan checks for CDN→origin, not just browser→CDN.
29. Propose protecting test/canary data during TLS interception testing.
30. Design checks for backup restore/replication connections and IAM scoping.
31. Explain 0-RTT replay risks and select API actions barred from early processing.
32. List metrics for cert expiry, handshake failures, and plaintext bypasses.
33. Propose change reviews when upgrading JDK/Spring Boot/drivers or adding new proxies.
34. Design a test proving an authorized API still fails closed when TLS fails.
35. Distinguish "TLS established," "peer verified," "properly authorized," and "data minimized."

### 28.2. Positive/Negative Test Matrix

| Test | Expectation |
| --- | --- |
| Browser to approved HTTPS hostname | Valid certificate, hostname, and protocol |
| Client to wrong hostname | Rejected by TLS validation |
| Client to untrusted CA | Rejected by TLS validation |
| Expired server cert | Connection fails per policy |
| TLS client missing cert when server requires mTLS | Handshake fails |
| Valid mTLS identity yet out-of-tenant request | Handshake may pass; app authorization denies |
| Valid user requesting own grades | TLS + authorization + minimal DTO all pass |
| HTTPS to proxy yet policy-violating HTTP upstream | Detected and blocked/remediated per config |
| Database TLS via pooler | Both hops verified independently |
| Broker listener permitting plaintext only | Policy error caught; sensitive flows refuse plaintext |
| API client redirected to HTTP | Sensitive data/tokens not forwarded automatically |
| CDN caches private responses | Never serves content to wrong audience despite HTTPS |
| Signed URL logged | Canary test detects and fixes logging |
| Valid cert rotation | Permitted clients connect; old cert governed per policy |
| Connection to unapproved vendor endpoint | Egress/authorization policy rejects despite valid TLS |
| App uses `trust-all` | Linter/review/negative test catches bypass |
| Valid TLS yet API returns excess sensitive fields | Data contract test catches violation |
| Packet capture/SSL key logs in public artifacts | Security/retention review catches leak |
| Test environment restore opens plaintext port | Authorized scan/regression catches misconfiguration |
| Broker/DB cert rotates without service reload | Alerts fire and staged recovery runs |

### 28.3. Mini-Lab Using No Production Data

Use an authorized test environment with test certs and a PII-free `/health` endpoint:

1. Start an HTTPS server with a certificate whose SAN matches the test host.
2. Connect with a client validating trust + hostname; record protocol and result.
3. Swap in an untrusted or SAN-mismatched cert; verify the client rejects it.
4. For mTLS, create a valid test client cert; verify other certs are rejected.
5. Keep valid mTLS yet invoke an out-of-scope action; server denies via app policy.
6. Insert a proxy/re-encryption hop; verify both hops separately.
7. Return a canary response with fake markers; verify logs contain no body/tokens.
8. Rotate to a new valid cert per rotation plan.
9. Verify HTTP fallback fails for sensitive actions.
10. Store metadata-only evidence, keeping private keys and decrypted packet captures out of shared artifacts.

### 28.4. Evaluation Criteria

A strong solution:

- Diagrams **every boundary**, not just browser URLs.
- Identifies **who terminates**, **who verifies certificates**, and **which hops re-encrypt**.
- Applies proper trust roots and hostname checks without error bypasses.
- Distinguishes mTLS identity from authorization.
- Links classification/purpose to minimal payloads and destinations.
- Includes negative tests for wrong host, invalid CA, downgrades, and wrong user scope.
- Details cert/key rotation and monitoring.
- Assesses logs, caches, backups, and test data.
- Separates verified test facts from assumptions or unverified gaps.

## 29. Encryption in Transit Implementation Checklist

### Inventory and Policy

- [ ] Inventoried browsers/mobile, CDNs, gateways, proxies, Spring Boot, DBs, brokers, caches, object storage, vendors, and backups.
- [ ] Every flow has an owner, source/destination identity, data classification, and purpose.
- [ ] Identified trust boundaries, network boundaries, and TLS termination points.
- [ ] Defined policies for TLS versions/cipher suites, certificate trust, and mTLS requirements.
- [ ] Documented mandatory encrypted hops and formally approved exceptions.
- [ ] Transmit only required fields/records per purpose; never serialize full entities simply because TLS is active.
- [ ] Authentication, authorization, tenant/field scoping, and export policies are independent of TLS.

### Certificates and Keys

- [ ] Certificates carry accurate SANs/hostnames, chains, and valid dates.
- [ ] Clients check CAs and hostnames; zero `trust-all`, `-k`, or `verify=false`.
- [ ] Truststores hold only needed trust material, no extra private keys.
- [ ] Keystores/private keys protected via secret management and access controls.
- [ ] Private keys and keystore passwords never committed/logged/exported.
- [ ] Assigned owners, expiry monitoring, renewal/rotation, revocation, and incident plans.
- [ ] Staged rollout and client verification plans exist for CA/truststore changes.
- [ ] Negotiated protocols/ciphers verified from actual clients.
- [ ] If using certificate pinning, rotation/recovery strategies are in place.

### Frontend, Proxy, and Services

- [ ] Public HTTPS endpoints verified against exact hostnames.
- [ ] HSTS/redirects deployed with subdomain inventories and mixed-content checks.
- [ ] Secure cookies and session/token handling fit app flows.
- [ ] CDN→origin enforces appropriate TLS policies and peer verification.
- [ ] Ingress→backend protected per policy; no direct HTTP bypasses.
- [ ] Proxy headers never trusted from untrusted clients.
- [ ] Service mesh mTLS boundaries and bypass ports verified.
- [ ] mTLS client identities mapped to principals with business permission checks.
- [ ] Zero plaintext fallback on certificate/handshake failures for TLS-mandated flows.

### Downstream and Derived Data

- [ ] PostgreSQL/JDBC verifies CA and hostname per driver, including pooler→DB.
- [ ] Kafka producers/consumers/brokers/connectors/registries use policy-compliant transport.
- [ ] Cache/Redis replication and client connections appropriately protected.
- [ ] Object storage uploads/downloads enforce secure transport, permissions, and purposes.
- [ ] Signed URLs enforce TTLs/actions/recipients; raw URLs/tokens never logged.
- [ ] Third-party APIs enforce exact hostnames, CA trust, egress allowlists, and data contracts.
- [ ] Backup/restore/replication links reviewed beyond disk encryption alone.
- [ ] Decrypted content at proxies/apps not over-retained in logs/caches/temp files.
- [ ] All data exports and downloads carry dedicated retention/authorization.

### Testing and Operations

- [ ] Positive tests cover every valid route.
- [ ] Negative tests cover invalid CAs, wrong hostnames, expired certs, and missing mTLS certs.
- [ ] Tests deny out-of-scope action/tenant/field requests even when mTLS passes.
- [ ] Tests block HTTP fallbacks, unsafe redirects, and port bypasses.
- [ ] TLS re-verified after upgrading JDKs, frameworks, drivers, proxies, or certificates.
- [ ] Monitoring tracks cert expiry, handshake errors, plaintext listeners, and drift.
- [ ] Incident response covers key compromise, misconfigured trust, expired certs, and TLS interception logs.
- [ ] Rotation runbooks never require disabling validation.
- [ ] Evidence logs flows, routes, versions, peer validation, and test outcomes under proper permissions.
- [ ] Raw tokens, private keys, decrypted payloads, or session key logs kept out of shared tickets.
- [ ] Checked test data, captures, APMs, CI artifacts, and lifecycles/retention.
- [ ] Unverified hops/copies explicitly flagged; never claim "end-to-end encrypted" after testing only the frontend.

## 30. Summary

**Encryption in transit means protecting data across every transit hop with appropriate cryptographic mechanisms and peer verification—not merely turning on HTTPS in the browser.** A system can run solid frontend TLS yet leave plaintext behind load balancers, skip DB certificate checks, leave broker listeners unencrypted, or log decrypted bodies at proxies.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the core workflow is **inventory data flows and classifications → define purposes and minimal data → design TLS/mTLS with PKI/trust/hostname verification → protect browser–gateway–service–DB–broker–storage–vendor and backups → verify every hop with positive/negative tests → govern certs/keys, logs, tokens, copies, retention, and access → monitor drift and handle incidents**.

Strong TLS **does not eliminate minimization**: recipients still must see only data needed for the purpose, even when the channel protects every byte on the wire. And an encryption decision is complete only after verifying **exact endpoints, exact permissions, exact content, and exact hop coverage**, rather than treating one successful handshake as proof for the entire architecture.

**Directional references:** RFC 8446 (TLS 1.3), RFC 5246 (TLS 1.2), RFC 9110 and relevant HTTP/HTTPS/HTTP/3 specs; OWASP Transport Layer Security Cheat Sheet, OWASP Authorization Cheat Sheet, and Logging Cheat Sheet; NIST SP 800-52 on TLS configuration and governance; official docs for Spring Boot SSL, Java JSSE/HttpClient, PostgreSQL JDBC SSL, Apache Kafka SSL/SASL, Kubernetes/service meshes, and active cloud load balancers/CDNs. The `example.test` domains, YAML, SQL, Java, proxy configs, metrics, and diagrams in this lesson are **strictly educational** and must be reconciled against live software versions, cryptographic standards, policies, contracts, and applicable obligations before deployment.
