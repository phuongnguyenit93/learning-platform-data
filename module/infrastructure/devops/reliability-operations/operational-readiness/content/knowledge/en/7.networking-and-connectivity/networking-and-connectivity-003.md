# Checking TLS Certificates, Trust Chains, and Renewal Procedures

A service can operate normally in a test environment yet fail in production if a TLS certificate expires, the hostname mismatches, an intermediate certificate is missing, or clients do not trust the issuing CA. Such failures can prevent users from connecting, cause service-to-service requests to be rejected, break health checks, or stop pipelines from calling endpoints. Checking certificates, trust chains, and renewal procedures is therefore part of the Operational Readiness Review (ORR).

In **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, networking and TLS directly affect availability, observability, incident response, and handoff. This lesson guides how to verify the certificate presented by an endpoint, how clients construct trust chains, how to validate hostnames and intended purposes, how to manage private keys, and how to safely renew and replace certificates. The goal is to prove connections are properly protected across critical flows and will remain operational throughout the service lifecycle.

## 1. How Does TLS Protect Connections?

TLS (Transport Layer Security) protects data exchanged between two endpoints. It provides encryption, integrity verification, and certificate-based peer identity authentication. With HTTPS, the server typically presents a certificate so the client verifies the server's identity. With mutual TLS (mTLS), the client also presents a certificate so the server verifies the client's identity.

During TLS connection setup, both sides negotiate protocol versions and cipher suites, perform key exchange, verify certificates per configuration, and establish session keys. After the handshake, application data is protected by session keys. A successful handshake alone does not prove the entire application works properly; it only proves a TLS connection was established under test conditions.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Ingress
    participant CA as Trust Store / CA
    C->>S: ClientHello (SNI, supported versions, cipher suites)
    S-->>C: ServerHello and server certificate
    C->>CA: Verify signature, chain, validity, hostname
    CA-->>C: Trust decision
    C->>S: Complete handshake / Finished
    S-->>C: Finished
    C->>S: Encrypted application data
```

Key concepts to distinguish:

- **TLS certificate:** digital certificate containing a public key and identifying details, signed by a CA or self-signed.
- **Private key:** secret key paired with the public key; must be protected and never shared in ORR records.
- **Certificate Authority (CA):** organization or system that issues and signs certificates.
- **Trust anchor:** root CA or trusted point configured in a client's trust store.
- **Certificate chain:** signature path from the server certificate through intermediate CAs to the trust anchor.
- **Trust store:** collection of CAs or certificates trusted by a client or runtime.
- **Keystore:** storage holding keys and certificates used by an application or runtime; terminology may vary by platform.
- **SNI (Server Name Indication):** hostname sent by the client during the handshake so the server selects the appropriate certificate/virtual host.
- **SAN (Subject Alternative Name):** list of DNS names or IP addresses for which the certificate is issued and validated.

## 2. Understanding X.509 Certificate Structure

An X.509 certificate typically contains subject, issuer, serial number, validity period, public key, CA signature, and extensions. During reviews, do not inspect only the subject name or expiration date. Check every field that directly affects whether clients accept the certificate.

| Field / extension | Meaning | What to verify |
|---|---|---|
| Subject | Identity described in the certificate. | Does info align with issuance conventions; modern hostnames must be verified via SAN. |
| Subject Alternative Name (SAN) | DNS names or IP addresses covered by the certificate. | The actual name the client connects to must match SAN per hostname verification rules. |
| Issuer | CA that signed the certificate. | Is the issuer the expected CA and can a chain be built? |
| Serial number | Certificate identifier assigned by the issuer. | Used to reconcile inventories, revocations, or investigations. |
| Not Before / Not After | Start and end times of validity. | Current time falls within validity; system clocks are synchronized. |
| Subject Public Key Info | Public key and key algorithm. | Key type and size meet organizational and client policies. |
| Key Usage | Cryptographic purposes allowed for the key. | Appropriate for signing, digital signatures, or key encipherment per certificate type. |
| Extended Key Usage (EKU) | Extended usage purposes, such as `serverAuth` or `clientAuth`. | Certificate is issued for the proper server or client role. |
| Basic Constraints | Indicates whether the certificate represents a CA. | Normal leaf certificates must not be marked CA; intermediate CAs must be valid. |
| Signature Algorithm | Algorithm used by the CA to sign the certificate. | Does not use algorithms prohibited by policy or clients. |

### 2.1. SAN and Hostname Verification

Clients verify whether the endpoint name they connect to appears in the certificate's SAN. For example, if a client connects to `api.example.com`, the certificate must contain the matching DNS SAN or a valid wildcard per hostname matching rules. A certificate listing `api.example.com` only in the Subject without a matching SAN may still be rejected by modern clients.

A wildcard certificate like `*.example.com` typically covers only one subdomain label under standard matching rules; it does not cover `a.b.example.com` or the bare root `example.com`. Never disable hostname verification to work around mismatch errors. Reissue a certificate with the right SAN or fix client/endpoint configuration to use the issued name.

If connecting via IP address, the certificate needs a matching IP SAN; a DNS SAN containing an IP-like string does not substitute for an IP SAN. When reverse proxies or ingresses are involved, verify both the hostname sent by clients via SNI and the hostname used for backend certificate verification.

### 2.2. Validity Period and System Clocks

Certificates carry `Not Before` and `Not After` timestamps. Clients reject certificates that are not yet valid or have expired. Clock skew can cause a valid certificate to appear not yet valid or expired. Verify NTP/time synchronization on servers, container hosts, nodes, and TLS-verifying components.

Expiration date is not the only factor. Certificates can be revoked before expiry; CAs can change policies; algorithms or key sizes can become deprecated; trust stores can stop trusting an issuer. Inventories and alerts must cover these dimensions as well.

## 3. Building and Verifying the Certificate Chain

A typical certificate chain has three tiers:

```mermaid
flowchart TD
    R[Root CA - Trust Anchor] --> I[Intermediate CA]
    I --> L[Leaf Certificate - Server or Client]
    L --> E[Endpoint using matching private key]
    T[Client Trust Store] -. trusts .-> R
```

- **Root CA:** usually a pre-installed trust anchor or one distributed via trust policies. Roots are typically self-signed and managed independently.
- **Intermediate CA:** signed by the root or a higher CA; used to issue leaf certificates while reducing direct use of the root key.
- **Leaf / end-entity certificate:** the server or client certificate containing the endpoint's public key and matching SANs.

Servers usually send the leaf certificate plus required intermediate certificates so clients can build the path. Root certificates generally need not be sent because clients must already hold trust anchors in their trust stores. Sending an untrusted root does not make an unknown CA trusted.

### 3.1. What Does Chain Validation Check?

A client or TLS library may check:

1. Is each certificate's signature valid under its issuer's public key?
2. Can a path be built from leaf through intermediates to a trust anchor?
3. Are the certificates within their validity windows?
4. Are any certificates revoked per configured revocation checks?
5. Do Basic Constraints, Key Usage, and EKU match the certificate role?
6. Does the hostname or IP the client connects to match the SAN?
7. Do signature algorithms, key types, and key lengths meet policy?
8. Are applicable CA constraints and policies satisfied?

Chain validation results depend on the client's trust store and policies. Browsers, OSes, Java runtimes, container images, service meshes, and network appliances may use different trust stores. A certificate trusted by one client is not necessarily trusted by all clients in the system.

### 3.2. Common Chain Errors

| Error | Possible cause | Verification direction |
|---|---|---|
| `unable to get local issuer certificate` | Missing intermediate or client lacks matching issuer. | Check the chain sent by the server and the client's trust store. |
| `self-signed certificate` / unknown CA | Self-signed certificate or CA absent from trust store. | Confirm expected CA, trust policy, and CA distribution source. |
| `certificate verify failed` | Invalid signature, dates, chain, purpose, or trust anchor. | Capture detailed TLS library error and inspect each certificate. |
| `hostname mismatch` | SAN lacks the hostname used by the client. | Compare URL/hostname, SNI, and SAN. |
| `certificate has expired` | Leaf or intermediate has expired. | Check `Not After` on every certificate in the chain and system clocks. |
| `certificate is not yet valid` | Before `Not Before` or clock skew. | Check timestamps and NTP. |
| `unsupported certificate purpose` | EKU or Key Usage mismatch. | Verify `serverAuth`/`clientAuth` and certificate purpose. |

## 4. Trust Stores, Keystores, and TLS Termination Points

A system may terminate TLS at multiple points: load balancer, ingress controller, API gateway, reverse proxy, service mesh sidecar, or the application itself. Each termination point may use its own certificates, private keys, and trust stores.

| Component | TLS role | What to verify |
|---|---|---|
| Public load balancer | Terminates TLS from internet or partner networks. | Certificate/SAN, chain, listener, SNI, expiry, and certificate update process. |
| Ingress / API gateway | Terminates TLS for routes or virtual hosts. | Referenced Secret, full chain, reload on Secret change, and correct routing. |
| Application server | Terminates TLS directly or mTLS. | Keystore, alias, key permissions, trust store, and protocol config. |
| Service mesh | mTLS between workloads or proxies. | CA bundle, workload identity, rotation, policy, and proxy state. |
| Outbound client | Verifies dependency certificates. | Runtime/container trust store, hostname verification, and internal CAs. |
| Batch / integration worker | Connects to APIs or partner systems. | Client certificate if mTLS, trust anchor, secret mount, and renewal process. |

### 4.1. Client Trust Stores

Trust stores hold CAs or certificates trusted by clients. Trust sources can come from the OS, Java `cacerts`, container images, application libraries, or custom configurations. When adding an internal CA, distribute it through controlled channels and verify fingerprints or issuers per organizational policy.

Do not arbitrarily add a leaf certificate to a trust store just to silence an error. Doing so creates unintended pinning, complicates renewal, and masks CA chain problems. Identify the proper trust anchor and distribute CAs per policy.

### 4.2. Keystores and Private Keys

Keystores or secret stores hold private keys and certificates required by endpoints. Private keys must be protected with least-privilege access, encryption at rest, auditing, and appropriate rotation. Where supported, use HSMs or managed key services to avoid exporting private keys.

Never send private keys via email/chat, commit them to repositories, or place them in evidence packages. To prove an endpoint possesses the matching private key, verify successful handshakes, key/certificate metadata, or challenge-signing workflows via approved tools without exposing the key.

## 5. One-Way TLS and Mutual TLS

In one-way TLS, the client verifies the server certificate. In mTLS, the server also requires the client to present a certificate; the server validates the chain and client identity against its trust store/policy.

| Aspect | One-way TLS | mTLS |
|---|---|---|
| Server certificate | Server presents to client. | Server presents to client. |
| Client certificate | Usually not required. | Client presents when requested by server. |
| Trust validation | Client verifies server. | Client verifies server and server verifies client. |
| Application identity | Often relies additionally on tokens/sessions/app auth. | Certificate provides connection-layer identity; app authorization still needs policies. |
| Operations | Renew server certificates and CA chains. | Renew both client/server certs, trust bundles, policies, and synchronized rollouts. |

mTLS does not automatically replace authorization. A valid client certificate proves an identity issued by a trusted CA/policy; the system still must decide which APIs or resources that identity can access. Map subject/SAN/SPIFFE ID or identity attributes to explicit authorization policies.

When deploying mTLS between services, clearly define the issuing CA, workload identity provisioning, trust bundles on both sides, certificate lifetimes, rotation mechanisms, behavior for invalid certificates, and transition handling for older workloads.

## 6. Checking Certificates with Tools

The commands below illustrate how to run checks. Replace hostnames, ports, and paths with approved environment values; never put private keys or secrets into command history or logs.

### 6.1. Checking the Certificate Presented by an Endpoint

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify 10 \
  -verify_hostname api.example.com \
  -showcerts \
  -verify_return_error </dev/null
```

This command connects to the endpoint, sends SNI, displays certificates presented by the server, and instructs OpenSSL to return verification errors. Read both `Verify return code` and handshake details. Results reflect only the endpoint, trust store, and OpenSSL version on the host running the command.

### 6.2. Inspecting Certificate Attributes

```bash
openssl x509 -in server.pem -noout \
  -subject -issuer -serial -dates \
  -ext subjectAltName \
  -ext keyUsage \
  -ext extendedKeyUsage
```

Fields to reconcile include subject/issuer, serial, validity dates, SAN, Key Usage, and EKU. To view the fingerprint:

```bash
openssl x509 -in server.pem -noout -fingerprint -sha256
```

Fingerprints help match certificates against inventories or approved records. Do not rely on fingerprints alone in place of chain and hostname verification.

### 6.3. Verifying a Chain from Files

Assuming `leaf.pem` is the endpoint certificate, `intermediates.pem` holds required intermediates, and `root-ca.pem` is the confirmed trust anchor:

```bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediates.pem \
  -purpose sslserver \
  -verify_hostname api.example.com \
  leaf.pem
```

This verifies the chain, server purpose, and hostname against the specified trust anchor. Use an OpenSSL version supporting these options and select the confirmed trust anchor. Chain paths can change during CA rollovers or cross-signing.

### 6.4. Checking Java Trust Stores

```bash
keytool -list -cacerts
keytool -list -keystore application-truststore.p12 -storetype PKCS12
```

These commands list entries in a trust store. Never embed keystore passwords directly in scripts or documentation. Determine which trust store the application actually uses: the default JVM trust store, a custom file, a framework-created trust manager, or a trust bundle mounted into the container.

### 6.5. Testing from the Actual Runtime Environment

Testing from an admin laptop is insufficient if production workloads run in containers with a different trust store. Where permitted, test from the exact image/runtime or an equivalent diagnostic workload using the same DNS, routes, proxies, SNI, and trust store as the application. Record the environment, timestamp, runtime, and CA bundle used.

## 7. Certificate Renewal and Replacement Procedures

Certificate renewal is a multi-step operational process. A newly issued certificate does not mean the endpoint is already using it. Verify private keys, chains, SANs, validity dates, secret distribution, reload/restart behavior, and client trust.

```mermaid
flowchart TD
    A[Inventory and expiry monitoring] --> B[Initiate renewal per policy]
    B --> C[Verify domain/identity and submit request]
    C --> D[CA issues leaf and chain]
    D --> E[Verify SAN, EKU, dates, issuer, key pair]
    E --> F[Store secret and distribute with controls]
    F --> G[Reload or rollout endpoint]
    G --> H[Test handshake from representative clients]
    H --> I{Connection and chain valid?}
    I -->|Yes| J[Update inventory and evidence]
    I -->|No| K[Rollback or remediate]
    K --> F
```

### 7.1. Building a Certificate Inventory

The inventory must cover every endpoint and internal flow, including public certificates, private CAs, mTLS client certificates, ingresses, load balancers, service meshes, databases, message brokers, partner APIs, and scheduled jobs.

Each record should include:

- Certificate ID or serial number and fingerprint.
- Hostname/SAN or workload identity.
- Issuer, chain/trust anchor, and CA type.
- TLS termination location, environment, account/cluster/namespace.
- Secret/keystore reference or certificate management system; never store the private key.
- `Not Before`, `Not After`, issue date, and revocation status if applicable.
- Technical owner, business owner, and on-call alert recipient team.
- Renewal method, domain/identity validation mechanism, and dependencies.
- Lead time needed for issuance, distribution, reload, and post-renewal checks.

### 7.2. Designing the Renewal Window

Do not wait until right before expiration to start. The renewal window must allow enough time for CA issuance, approvals, DNS challenges, multi-environment rollouts, and troubleshooting. Exact timing depends on certificate lifetime, CA policies, and organizational deployment lead times.

Configure multi-threshold alerts, such as early warnings to owners, high-priority alerts as expiry approaches, and escalations if renewal remains incomplete. Alert from the certificate inventory, not solely from a load balancer dashboard. Internal certificates or client certificates may not appear in public endpoint monitors.

### 7.3. Issuance and Renewal Mechanisms

Common approaches:

- **Manual CA workflow:** operators generate a CSR, submit to the CA, receive the certificate and chain, verify, and install. Requires clear checklists and accountability, as steps or endpoints are easily missed.
- **ACME:** automates domain control proof and issuance/renewal. Challenges can be HTTP-01, DNS-01, or TLS-ALPN-01 depending on CA/client and endpoint type. DNS credentials must be protected and least-privileged.
- **Kubernetes cert-manager:** controller manages `Certificate` resources, creates CSR/ACME requests per issuer, saves outputs to `Secret`, and tracks renewal. Monitor `Certificate`/`CertificateRequest`/`Order`/`Challenge` status, issuers, Secrets, and ingress/workload reload behavior.
- **Cloud certificate manager:** provider manages issuance and renewal for load balancers/gateways. Check certificate attachment status, domain validation, region/scope, and how applications pick up new versions.
- **Service mesh PKI:** control plane or internal CA issues short-lived workload certificates and rotates them automatically. Monitor the CA, trust bundles, proxy readiness, and compatibility during CA transitions.

Automated renewal reduces manual work but does not eliminate operational oversight. DNS challenges can fail due to permissions or propagation; issuers can lose connectivity; Secrets can update without ingresses reloading; clients may not trust a new CA. Every mechanism requires status alerting and end-to-end checks.

### 7.4. Verifying Private Key and Certificate Pairs

The new certificate must match the private key used by the endpoint. If a CSR was created from a different key, the wrong certificate was installed, or secret mounts are out of sync, TLS handshakes will fail. Compare the certificate's public key with the public key derived from the private key using appropriate tools without exporting or printing the private key. Procedures must keep key material inside protected systems.

### 7.5. Deploying Replacements and Reloading

Once a secret or certificate is updated, the endpoint must actually load the new certificate. Depending on the platform, this may require reloading a process, restarting pods, rolling out deployments, or updating listeners. Some applications read keystores only at startup. Verify real reload behavior and avoid simultaneous restarts that cause outages.

During CA transitions, trust overlap may be required: clients temporarily trust both old and new CAs while server/client certificates are replaced. Remove the old CA only after confirming no active endpoints or valid clients still rely on it. Plans must cover trust bundle rollouts and cached certificates or infrequently updated devices.

## 8. Certificate Renewal and Incident Management

A renewal procedure must define actions when automation fails or certificates near expiry. Runbooks should explain how to locate the certificate owner, check which certificate an endpoint presents, inspect chains, verify CA/issuer, reissue, update secrets, reload, test, and roll back.

| Scenario | Observable symptoms | First action |
|---|---|---|
| Expiring certificate | Expiry alert or low remaining time in inventory. | Confirm owner, renewal status, CA, and remaining deployment window. |
| Renewal job failure | ACME order/challenge error, cert-manager `Ready=False`, or cloud manager validation pending. | Check issuer, DNS/HTTP challenge, credential permissions, and controller logs. |
| Endpoint still presents old cert | Secret updated yet handshakes return old serial/fingerprint. | Check reload/restart, Secret reference, replicas, and load balancer listeners. |
| Chain missing intermediate | Client reports unable to get issuer or unknown CA. | Check full configured chain and client trust store. |
| SAN mismatch | Hostname verification failed. | Check SNI, hostname used by client, and SAN; reissue certificate if needed. |
| Client rejects new CA | Only a subset of clients fail after CA rotation. | Verify trust bundle rollout, runtime trust store, and overlap plan. |
| Expired mTLS client certificate | Server rejects client or handshake alert. | Identify client identity, renew cert, update secret, and test policy. |
| Private key mismatch | TLS handshake/config fails to load cert/key pair. | Check public key correspondence in a protected environment; deploy matching pair. |

If an expired certificate causes an outage, prioritize restoring secure connectivity. Never disable certificate verification, hostname verification, or mTLS just to get traffic flowing again. Use a valid certificate, proper chain, and approved trust store. If a CA switch or configuration change is required, document the decision, impact scope, and rollback steps.

## 9. Pre-ORR TLS Verification Procedure

### Step 1: Map Connectivity Flows

List key inbound, outbound, and service-to-service connections. Record source, destination, hostname, port, protocol, TLS termination point, client runtime, and whether mTLS is used. Include health checks, callbacks, webhooks, batch jobs, and partner systems if they affect functionality.

### Step 2: Build Certificate and CA Inventory

Locate certificates across load balancers, ingresses, gateways, application keystores, service meshes, databases, brokers, and client secrets. Record SAN, issuer, serial/fingerprint, expiry, EKU, owner, usage location, and trust anchor. Identify which certificates are issued automatically and which still rely on manual processes.

### Step 3: Verify Live Endpoints

Connect to endpoints with the proper hostname/SNI and port from representative networks or runtimes. Record the certificate chain presented by the server, serial/fingerprint, SAN, validity dates, protocol, handshake result, and any verification errors. Check individual replicas or listeners if endpoints could have inconsistent configurations.

### Step 4: Verify Chains and Trust Stores

Verify leaf, intermediate, and trust anchors. Test across critical client types: browser/OS, JVM, containers, service mesh, integration workers. Confirm which trust store clients use and how internal CAs are distributed.

### Step 5: Verify Hostnames, Purposes, and Policies

Compare hostname/SNI against SAN; check EKU, Key Usage, Basic Constraints, validity dates, algorithms, and key sizes against policy. For mTLS, verify both server validation of client certificates and client validation of server certificates, plus identity mapping to authorization policies.

### Step 6: Check Alerts and Renewal Workflows

Confirm the inventory includes all certificates, expiry alerts route to owners/on-call, renewal jobs operate properly, issuer/ACME credentials retain appropriate permissions, and troubleshooting instructions exist for job failures. Check private CA certificates, client certificates, and non-public endpoints too.

### Step 7: Rehearse Renewal or Rotation

In permitted environments, run a renewal or rotation test. Verify certificate/key pairing, chains, secret updates, reloads, post-replacement connectivity, trust overlap if applicable, and rollback. If production rehearsal is not possible, state the test environment and differences from production.

### Step 8: Document Evidence and Decisions

Link results to ORR criteria. Any flaw in chains, hostnames, expiry, renewal, trust distribution, or mTLS requires a finding with impact, owner, due date, and closure criteria. Unresolved risks must be evaluated by decision owners per policy.

## 10. TLS Evidence to Include in ORR Records

| Category | Usable evidence | Required details |
|---|---|---|
| Endpoint certificate | TLS scan/handshake output from endpoint with test timestamp. | SAN, issuer, serial/fingerprint, validity, server-presented chain. |
| Chain validation | Verification results from representative clients/runtimes. | Trust anchor, intermediate path, verification result, and tool/runtime. |
| Hostname validation | Connection results with proper SNI/hostname. | Hostname used, matching SAN, and verification result. |
| Trust store | Trust store inventory or configuration. | Trusted CAs, distribution source, version, and owner. |
| mTLS | Mutual handshake results and policy mappings. | Client/server certificates, EKU, identity, and granted permissions. |
| Expiry monitoring | Dashboards, alert rules, and alert routing tests. | Days remaining, alert recipient owner, escalation, and test timestamp. |
| Renewal automation | Renewal logs, controller/ACME or cloud manager status. | Issuer, challenge, timestamp, issuance status, and any errors. |
| Rotation test | Certificate/CA replacement record and post-rollout checks. | New certificate presented by endpoint, clients retain trust, rollback tested. |
| Private key handling | Secret management policy, access controls, and audits. | Key not exposed, owner, scope, rotation, and storage method. |
| Runbook | Reviewed/rehearsed guide for renewal and TLS troubleshooting. | Trigger conditions, verification steps, actions, escalation, and rollback. |

Never store private keys, keystore passwords, or ACME tokens in the evidence register. To illustrate configurations, redact secrets and store paths to access-controlled secret stores. Evidence needs timestamps because certificates, trust bundles, and endpoint configs can change rapidly.

### Certificate Inventory Template

```yaml
certificate_id: CERT-API-001
service: order-api
environment: production
endpoint: api.example.com:443
tls_termination: ingress-controller
san:
  - DNS:api.example.com
issuer: "Example Intermediate CA 02"
serial_number: "example-serial"
sha256_fingerprint: "record-fingerprint-reference"
not_after: "2027-03-15T00:00:00Z"
trust_anchor: "Example Root CA"
extended_key_usage:
  - serverAuth
renewal_method: cert-manager-acme
secret_reference: "namespace/order-api-tls"
owner: "Platform Networking"
renewal_alerts:
  - "30 days"
  - "14 days"
  - "7 days"
last_verified_at: "2026-12-01T10:00:00+07:00"
```

This is a structural reference template. Fingerprints, serials, and validity dates must come from real certificates; never use placeholders to declare readiness.

## 11. End-to-End Example: Order API and mTLS to Payment Service

Suppose Order API receives HTTPS from clients at `api.shop.example`, then calls Payment Service via mTLS inside the cluster. Ingress terminates public TLS; the service mesh establishes mTLS between workloads.

### Inbound Connection

Clients send SNI `api.shop.example`. Ingress must present a certificate whose SAN covers this hostname and whose chain matches client trust stores. ORR must verify live endpoints from representative networks, not just inspect Secret YAML. If multiple ingress replicas or regions exist, test relevant endpoints to avoid inconsistent configurations.

### Service-to-Service Connection

Order API and Payment Service use mesh-issued workload identities. Each proxy presents its workload certificate and validates the peer's certificate against the trust bundle. Mesh policy allows only Order API's identity to call required Payment Service routes. A valid certificate proves the peer holds an identity issued by a trusted CA; authorization policies must still restrict actions.

### Renewal and Rotation

Ingress certificates renew via ACME/cert-manager; workload certificates rotate automatically on short lifetimes via the mesh. The team must verify both mechanisms: cert-manager reports `Ready` and updates the Secret; ingress actually reloads; mesh proxies pick up new certificates; trust bundles remain compatible; requests from Order API to Payment Service continue succeeding. If rotating the mesh CA, enforce a trust overlap period and verify no workloads still rely on the old CA before removing it.

### Sample Acceptance Criteria

| ID | Criterion | Evidence |
|---|---|---|
| TLS-IN-01 | Ingress presents a valid certificate whose SAN matches `api.shop.example` and whose chain validates on representative clients. | Handshake result, certificate chain, SAN, and timestamp. |
| TLS-IN-02 | Expiry alerts route to owners/on-call per agreed thresholds. | Alert rules, test notifications, and owner mapping. |
| TLS-INT-03 | Order API and Payment Service complete mTLS; peer identity maps properly to policies. | Mesh telemetry, mTLS tests, and authorization policies. |
| TLS-ROT-04 | Renewal/rotation updates certificates across all relevant endpoints/replicas without exceeding allowed disruption. | Rotation exercise, post-change handshakes, and rollout records. |
| TLS-KEY-05 | Private keys reside in appropriate secret management accessible only to authorized principals. | Policies, access reviews, and redacted audit records. |

If the ingress certificate is valid yet an internal JVM client does not trust the CA, inbound flows may work while outbound calls fail. Checks must therefore include actual client runtimes and trust stores of every key workload type.

## 12. Handling TLS-Related Risks and Findings

A TLS finding must state affected endpoints or flows, certificates/CAs involved, client types, symptoms, evidence, impact, owner, deadline, and closure criteria.

Example:

> **TLS-CL-007 — JVM trust store missing new internal CA**  
> Observation: `curl` in a diagnostic container verifies the endpoint successfully, whereas the Java workload fails with `PKIX path building failed`.  
> Unknowns: Whether the JVM uses the default trust store or a custom trust store mounted from a Secret.  
> Clarification needed: Confirm actual trust store, CA bundle version, and reload mechanism.  
> Impact: Order API may fail to call Payment Service after CA rotation.  
> Closure criteria: Representative Java workload validates the chain after trust bundle update; negative test with untrusted CA remains rejected.

Never close a finding solely because a different tool succeeded. Verify with the affected runtime and connectivity flow. If granting temporary risk acceptance, document authorized approver, scope, mitigations, and review date. Skipping certificate validation or disabling mTLS is never an acceptable fix.

## 13. Maintaining Readiness After Deployment

Post-release, owners must maintain inventories, expiry monitoring, renewal automation, trust stores, and runbooks. The following changes should trigger a re-review:

- Changing domains, hostnames, DNS, ingress, load balancers, or TLS termination points.
- Changing CAs, intermediates, trust anchors, algorithms, or certificate policies.
- Adding client runtimes, container images, JVM versions, or devices needing to trust new CAs.
- Enabling mTLS, changing workload identities, or altering authorization policies.
- Changing issuance/renewal mechanisms, DNS providers, ACME issuers, or secret management.
- Changing topology, adding regions/clusters, or new endpoints.
- Changing on-call schedules, owners, or TLS incident procedures.

Monitoring renewal must observe both issuance status and active usage status. A `Ready=True` Certificate resource does not guarantee every ingress has reloaded. Expiry alerts are insufficient without an owner and runbook. Verify endpoint fingerprints/serials after renewal and test from representative clients to confirm changes took effect.

## 14. Pre-ORR Practical Checklist

- [ ] Key inbound, outbound, and service-to-service flows are listed.
- [ ] TLS termination points, hostnames, ports, SNI, and client runtimes are identified.
- [ ] Inventory exists covering certificates, CAs, issuers, SANs, serials/fingerprints, owners, and expiries.
- [ ] Full leaf and intermediate chains are presented; trust anchors exist in appropriate trust stores.
- [ ] Hostname/IP verification and EKU/Key Usage match intended roles.
- [ ] Certificate validity periods and system clocks are verified.
- [ ] Trust stores of key OSes, JVMs, containers, meshes, and integration clients are verified.
- [ ] For mTLS, both sides validate certificates and authorization policies enforce proper identities.
- [ ] Private keys are protected; absent from repositories, logs, and evidence packages.
- [ ] Renewal automation has owners, alerts, permissions, and status checks.
- [ ] Rotation/reload has been tested; endpoints actively present new certificates.
- [ ] Trust overlap and CA rollover plans exist where needed.
- [ ] Runbooks covering expiry, chains, hostnames, trust, and renewal failures have been reviewed/rehearsed.
- [ ] Evidence carries timestamps, environments, runtimes, sources, and clear limitations.
- [ ] Findings and risk acceptances have owners, deadlines, mitigations, and closure criteria.

A service can be considered TLS-ready only when critical connections are verified by the proper clients/runtimes, certificate chains and hostnames are valid, private keys are protected, and renewal processes detect and handle errors before certificates expire. This evidence must be maintained throughout the service lifecycle so each change in CA, endpoint, or environment can be re-evaluated with confidence.
