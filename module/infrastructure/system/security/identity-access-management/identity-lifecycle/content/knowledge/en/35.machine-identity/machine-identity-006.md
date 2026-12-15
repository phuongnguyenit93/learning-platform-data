# Certificate Renewal in Machine Identity and IAM Identity Lifecycle Management

## 1. What Is Certificate Renewal?

**Certificate renewal** is the process of **issuing and deploying a new digital certificate** before the currently active certificate expires or needs replacement per policy. In **machine identity** management, digital certificates—commonly **X.509 certificates**—help a server, API, application, device, service, or workload prove an identifier and establish trusted connections. Renewal must ensure **zero connection disruption, no weakening of authentication, and no uncontrolled residual old credentials**.

For example: API `invoice-api.billing.svc.cluster.local` uses a TLS certificate issued by an internal CA. The certificate is nearing expiry. If operations merely uploads the new certificate to a secret store while the load balancer or Pod continues serving the old certificate, the system will still suffer TLS failures when the old certificate expires. A "successful renewal" at the CA **does not mean the service is successfully using the new certificate**.

Within module **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`**, Certificate renewal belongs to the **Machine identity** chapter and connects with **Joiner–Mover–Leaver (JML)** identity lifecycle management. Human identities are verified, provisioned, granted access, reviewed, and revoked through **IdP/SSO, SCIM, RBAC/ABAC**; similarly, machine identities require **owner registration, certificate/credential issuance, maintenance and rotation, trust/role updates on duty changes, and revocation when workloads stop**. Machine certificates also tie into service accounts, workload federation, PAM, auditing, and reducing residual access.

**Learning outcomes:** after this lesson, readers can distinguish renewal from rekeying, CA rotation, and revocation; design an issue–deploy–verify certificate pipeline; automate with ACME or certificate controllers where suitable; perform zero-downtime rollovers; verify TLS/mTLS and role authorization; and organize alerts, audits, and incident response.

> **Principle:** certificate renewal is complete only when **every usage point has received the new credential, proven valid handshakes/identities, lost no permitted functionality, gained no unintended permissions**, and old certificates/keys are handled per policy.

## 2. Concepts to Distinguish

| Term | Meaning | Do Not Confuse With |
| --- | --- | --- |
| **Certificate** | Credential binding a public key to names/identifiers and issuer-signed metadata | Does not contain the private key used to prove key possession |
| **Private key** | Secret key matching the public key, used in handshakes/signing per algorithm | Never share via tickets, chat, or logs |
| **Public key** | Public key embedded inside the certificate | Does not replace checking issuer, SAN, validity, and trust |
| **CSR** (*Certificate Signing Request*) | Signing request carrying public key and requested metadata, proven by matching key | A CSR is not automatically a trusted certificate |
| **CA** (*Certificate Authority*) | Authority/service issuing certificates per profile/policy | A CA signature does not automatically grant all app permissions |
| **Certificate chain** | Path of leaf → intermediate CA → trust anchor | A valid leaf is insufficient if chain or trust is wrong |
| **Trust store** | Set of CAs/keys trusted by the verifier per policy | Not a place to store private keys |
| **Renewal** | Obtaining a new certificate replacing an old one per lifecycle | May reuse the existing key or generate a new key per policy |
| **Rekey / key rotation** | Generating a new key and transitioning to it | Differs from merely updating `notAfter`/certificate serial |
| **Reissuance** | Issuing a replacement certificate, potentially changing SAN/issuer/profile | Does not imply revoking the old certificate |
| **Revocation** | CA/PKI marking a certificate untrusted prior to expiry | Effectiveness depends on how verifiers process revocation |
| **Rollover** | Transition window between old and new certificates/keys/CAs | Never leave dual trust roots wider than needed indefinitely |
| **Expiry** | Passing the certificate's `notAfter` timestamp | Never wait until expiration to begin replacement |

"Renew" in product UIs may be implemented as **fresh issuance, same-key or new-key**, or via separate `replace/reissue` workflows. Systems must document **actual product semantics, key policy, and issuance sources**, avoiding assumptions that a "renew" command simultaneously rotates keys, revokes old certificates, and reloads every application.

## 3. Where Do Machine Identities Use Certificates?

Certificates appear in many **machine-to-machine authentication** flows, though **not all machine identities use X.509**.

| Scope | Presenter | Verifier | Meaning |
| --- | --- | --- | --- |
| **HTTPS/TLS server** | Website, API, reverse proxy, load balancer | Client/browser/service | Authenticates server name and secures channel |
| **Mutual TLS (mTLS)** | Both server and client workloads | Each side per trust policy | Bidirectional authentication between services |
| **Service mesh** | Sidecar/proxy or workload proxy | Mesh trust domain and peer proxy | Authenticates workloads within the mesh |
| **Database TLS** | DB server, optionally DB client | Application and DB | Secures access and authenticates endpoints |
| **Device identity** | Gateways, IoT devices, edge agents | Devices/management plane | Proves device belongs to the system |
| **Code/artifact signing** | Signing identity using cert or key | Artifact verifier | Verifies software provenance and integrity |
| **Kubernetes webhook** | Webhook endpoint | Kubernetes API server | Trusted TLS connection to webhook |
| **Internal PKI** | Various service accounts/machines | API gateway/CA verifier | Identification under internal CA |
| **Cloud federation** | May use signed OIDC tokens instead of certs | STS/cloud IAM | Does not necessarily involve X.509 renewal |

**TLS server certificates differ from code-signing or data-encryption certificates** in purpose, **Key Usage (KU), Extended Key Usage (EKU)**, and verification logic. Never take a TLS server certificate and use it to sign artifacts or for client-auth if its profile forbids it.

## 4. X.509 Fields That Determine Safe Renewal

An X.509 certificate typically has fields requiring validation:

| Field/Extension | Meaning | Impact on Renewal |
| --- | --- | --- |
| `Subject` | Subject name/identifier details | Do not rely solely on Common Name for modern hostname matching |
| **Subject Alternative Name (SAN)** | Certified DNS, IP, URI, or other identifier types | Must include the exact names/workload IDs actually checked by verifiers |
| `Issuer` | CA that signed the certificate | Renewing under a different issuer may require trust rollouts |
| `Serial Number` | Issuer-assigned certificate serial | New certificates typically carry a new serial |
| `notBefore` / `notAfter` | Validity window | Input for scheduling, alerts, and clock checks |
| `Subject Public Key Info` | Public key and algorithm | Binds to the private key requiring protection |
| **Key Usage / EKU** | Purposes such as `serverAuth`, `clientAuth` | Wrong profile can cause handshake rejections |
| **Basic Constraints** | Whether cert is CA or leaf, and path limits | Reject leaf certs misconfigured as CAs |
| **Authority/Subject Key Identifiers** | Assists chain construction | Useful during CA/key rollovers |
| **Policy/OID/extensions** | Other PKI-specific attributes/profiles | May affect client policy checks |
| **Signature Algorithm** | Algorithm signing the certificate | Must satisfy current crypto/compatibility policies |

**SAN is central to TLS server name validation.** For example, a certificate holding only `DNS:api-a.internal.example.test` must not serve `api-b.internal.example.test` if hostname B is absent from SAN. Renaming a host or workload identity may require **reissuance with a new SAN**, not merely extending the old certificate's expiry date.

An unexpired certificate with an untrusted issuer, wrong EKU, mismatched private key, or policy invalidation **can still be unusable**. Monitoring `notAfter` alone is insufficient.

## 5. Inventory: Finding Every Certificate and Usage Point

Safe renewal is impossible if the organization does not know where certificates live or who owns them. A **certificate inventory** must capture both **credential objects** and **deployment targets**.

| Data | Example | Purpose |
| --- | --- | --- |
| `certificateId` | ID in PKI/certificate manager | Lifecycle tracking |
| `serial` + `issuerId` | Serial and authoritative CA | Distinguish certs with the same subject |
| `fingerprintSha256` | SHA-256 fingerprint | Identify exact certificate bytes |
| `subject` / `san` | Signed DNS/URI/IP | Verify names and workload identities |
| `notBefore` / `notAfter` | UTC ISO timestamp | Calculate remaining lifetime |
| `keyAlgorithm` / `keyRef` | RSA/ECDSA or HSM/KMS key ref | Enforce key policy |
| `issuerProfile` / `eku` | Internal TLS client or server | Ensure intended usage |
| `serviceId` / `ownerTeam` | Service registry and backup owner | Accountability for renewal |
| `deploymentTargets` | LB, gateway, Pod, VM, DB, webhook | Confirm replacement across all nodes |
| `trustConsumers` | Which clients/mesh/partners trust chain | Prepare CA rollovers |
| `automationPolicy` | ACME, cert-manager, internal CA API | Identify orchestrator |
| `lastRenewedAt`, `lastVerifiedAt` | Credential replacement and test timestamps | Auditing and alerting |
| `environment` / `tenant` | Prod/staging and resource scope | Prevent cross-scope cert sharing |

**One DNS name may terminate TLS in multiple places**: CDN, edge load balancer, ingress controller, API gateway, and backend. Renewing at ingress does not automatically update the CDN or another region.

### Inventory Sources

Combine **CA issuance records**, certificate managers, Kubernetes Secrets/`Certificate` resources, ingress configs, load balancer APIs, service mesh control planes, CMDB/service registries, and authorized **active TLS endpoint observations**. Never scan outside authorized boundaries; discovery results must also record **observation timestamp and scope limits**.

**Never use fingerprint as a stable service identity**: fingerprints change on renewal. Use a stable `serviceId`/workload identity to link multiple certificates and key versions, while using fingerprints to identify **credential versions**.

## 6. Validity Policies and When to Start Renewal

Certificates have a **hard expiration** at `notAfter`. Schedule renewals based on **remaining lifetime, reissuance time, rollout duration, and incident buffers**.

A helpful model:

```text
Time remaining = notAfter - now

Renewal lead time should cover:
  validation + CA issuance
  distribution and activation
  canary + full rollout
  verification from multiple vantage points
  retry/backoff and incident window
  risk-based safety margin
```

Reminders like **30/14/7 days** work for long-lived certificates, yet **are not universal standards** and fail when certificates live only hours or days. For short-lived workload certificates, renewal occurs multiple times daily via automated controllers.

### Triggers for Early Renewal/Reissuance

- Approaching `notAfter` or CA-mandated profile transition.
- Changed SAN/hostname, service identity, or environment type.
- Migrating PKI, intermediate CA, or cryptographic algorithm.
- Private key nearing policy-mandated rotation.
- Changed owner, deployment region, or trust mechanism.
- Misconfigured EKU, chain, or certificate deployment detected.
- Suspected credential exposure (**incident**—may require immediate revocation and rekeying rather than routine renewal).

**Never rely on a calendar cron running on the final day.** If the CA is unavailable, domain validation fails, firewalls change, or a product fails to reload the certificate, expiration can hit before remediation finishes.

## 7. State Machine for the Certificate Renewal Lifecycle

Separate **issuance state** from **deployment and runtime verification state**. CA returning `"Issued"` is not the finish line.

```mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> RENEWAL_DUE: Policy trigger
    RENEWAL_DUE --> REQUESTING: Validate owner and config
    REQUESTING --> ISSUED: CA approves and issues
    REQUESTING --> BLOCKED: Failed validation/CA
    ISSUED --> STAGED: Store new cert/key safely
    STAGED --> CANARY: Deploy limited endpoints
    CANARY --> DEPLOYING: Chain, identity and handshake pass
    CANARY --> BLOCKED: Verification fails
    DEPLOYING --> VERIFIED: All required endpoints pass
    DEPLOYING --> PARTIAL: Some endpoints old/failed
    PARTIAL --> DEPLOYING: Retry/remediate
    BLOCKED --> REQUESTING: Fix and retry
    VERIFIED --> OLD_CERT_RETIRE: End overlap when safe
    OLD_CERT_RETIRE --> INVENTORIED: Next cycle and evidence
```

This is an **illustrative workflow model**. Automated CAs may renew and rotate repeatedly, whereas suspected-compromised certificates branch into a dedicated **incident containment/compromise** flow.

### States That Should Remain Independent

```text
issuanceState   = ISSUED
deploymentState = PARTIAL
runtimeState    = SOME_ENDPOINTS_SERVE_OLD_CERT
oldKeyState     = STILL_PRESENT
overallState    = RENEWAL_INCOMPLETE
```

If dashboards show only `ISSUED`, operators easily miss certificates sitting in a vault while **a node still serves the old chain**. To mark completion, compare **observed endpoint fingerprints and chains** against the expected credential.

## 8. End-to-End Flow: From CA to Verified Handshake

```mermaid
sequenceDiagram
    autonumber
    participant O as Service owner/PKI policy
    participant C as Renewal controller
    participant K as Key store / HSM / Secret manager
    participant A as Issuer / CA
    participant D as Deployment target
    participant V as TLS/mTLS verifier
    participant E as Evidence/audit
    O->>C: Owner, identity/SAN, profile, renewal policy
    C->>K: Generate/locate protected private key
    K-->>C: Key reference and CSR/public-key proof
    C->>A: Request certificate using approved identity
    A->>A: Authenticate request, validate identifiers/policy
    A-->>C: New certificate + chain
    C->>K: Store cert/key references and versions
    C->>D: Stage and activate new version
    C->>V: Verify handshake, SAN/EKU/chain and actual endpoint
    V-->>C: Pass/fail with observed certificate version
    C->>E: Record issuance, deployment and verification
    C->>C: Retire old material after safe overlap
```

Exact steps vary across CAs, ACME, cloud certificate managers, and service meshes. **The private key does not need to pass through the renewal controller**: ideally keys are generated and kept inside HSM/KMS/keystores or at the workload, exporting only the **CSR** or public-key proof where supported.

### Never Leak Private Keys During Renewal

CSRs **do not contain private keys**. Renewal APIs/CI jobs should hold only the minimal permissions needed to request signing and deploy to authorized endpoints. Where a provider requires uploading a private key, evaluate transport, secret storage, logging, operator privileges, and alternatives that keep keys local.

## 9. CSRs and Identity Verification Before Issuance

A **Certificate Signing Request (CSR)** is typically generated from a key pair and carries the public key plus requested attributes. A CA must never sign arbitrary SANs or URIs proposed by a client; it must verify **the requester holds authority for that identity/name** per CA policy.

A controlled workflow:

1. Verify `serviceId`/workload and active owner in the registry.
2. Select **certificate profile**: TLS server, TLS client, signing, or other.
3. Verify SAN, tenant, namespace, DNS, and trust-domain requirements.
4. Generate key pair per policy; protect the private key.
5. Generate CSR and verify public key and subject/SAN fields.
6. CA authenticates signing authority and runs policy checks.
7. Receive leaf certificate and appropriate intermediate chain; check `notBefore/notAfter`, SAN, EKU, and key algorithm.
8. Record certificate ID/serial/fingerprint, key reference, and source/approval.
9. Deploy only if profile and mapping to service identity match.

**Never rely on CN alone for modern hostname verification.** When a server requires `api.billing.internal.example.test`, the certificate must carry the matching DNS SAN. For mTLS clients, identity mapping may use URI SANs (e.g., SPIFFE models) or other policy-defined identifiers; **which names are trusted must be governed by verifiers and CA issuer policies**, not merely because a string appears in SAN.

## 10. Key Rotation: When Must Keys Be Replaced?

"Certificate renewal" can **reuse the existing key** or **issue a new key pair for the same service**. Policy must clarify requirements by algorithm, risk tier, environment, and platform capability.

| Option | Advantage | Risk / Note |
| --- | --- | --- |
| **Renew with same key** | Fewer changes on certain legacy systems | If the key ever leaked, the new cert is also threatened; fails key rotation goals |
| **Renew and generate new key** | Limits key lifetime and strengthens control | Must distribute/match keys per endpoint, manage versions, and reload |
| **Change algorithm/key size** | Meets updated security or compatibility policies | Must verify legacy client support |
| **Keys kept in HSM/TPM** | Restricts private-key extraction from hardware/vault | Requires CSR support, recovery, HA, and dedicated lifecycle |
| **Workload-generated ephemeral keys** | Automated and reduces long-lived secrets | Requires trusted controller and protected workload registration |

**If private-key compromise is suspected, never reuse the key during renewal.** That situation requires **incident response, fresh key generation, fresh certificate issuance, credential replacement at all targets, revocation evaluation, and active-session impact analysis**.

### Always Verify Key–Certificate Matching

The leaf certificate must contain the public key matching the private key active at the endpoint. Make this a deployment/canary check; on mismatch, TLS servers fail to start or reject handshakes. With HSMs, use **public-key/key-reference checks** instead of exporting private keys.

## 11. ACME: Automated Certificate Requests and Renewals

**Automatic Certificate Management Environment (ACME)** standardizes automated certificate lifecycle management per CA policy. It is especially suited to TLS server certificates when **supported by the CA and environment**.

Conceptual flow:

1. The ACME client registers an account/key with the CA.
2. Client requests a certificate for identifiers (usually DNS names).
3. CA issues challenges proving control over those identifiers via supported methods.
4. Client completes challenges and CA validates them.
5. CA issues the certificate; client deploys and saves metadata.
6. Controller repeats on the renewal schedule, monitors expiry, and verifies endpoints.

### Common Challenges

| Mechanism | Control Proof | Notes |
| --- | --- | --- |
| **HTTP-01** | Verification resource served over HTTP for DNS name | Needs suitable routing/ports/environment; unusable for all hostnames |
| **DNS-01** | Specific TXT record published in DNS | Useful for wildcards/non-public HTTP; DNS credentials must be tightly scoped |
| **TLS-ALPN-01** | Challenge via TLS with dedicated ALPN | Requires connection/port and compatible proxy setup |

No single mechanism **fits every private/internal name**. **Public CAs do not necessarily issue arbitrary internal names**; internal PKI or private CAs may be needed under dedicated trust policies.

**Securing DNS automation:** never give an arbitrary Pod a DNS API token able to edit every zone just for DNS-01. Use minimal-scoped credentials, secrets managers, and per-zone/record permissions where providers support them.

### Typical ACME Failures

Failed domain validation, slow DNS propagation, HTTP route blocked by proxies, lost ACME account keys, CA rate limits, insufficient account permissions, or ingress changes. Automation needs **backoff, alerts, bounded retries**, and adequate margin before `notAfter`.

## 12. Automating Renewal: Schedulers, Controllers, and Policies

Manual renewal works for a few special certificates yet scales poorly. At high machine-identity counts, automate **inventory → renew → deploy → verify → evidence**.

A controller should support:

- Reading **certificate inventory** from authoritative sources and discovering unmanaged certificates.
- Triggering based on `notAfter`, lead time, risk tier, and profile—not one hard-coded threshold for all workloads.
- Validating **service owner and lifecycle status** prior to reissuance.
- Enforcing identity/SAN/EKU/algorithm/CA policies and blocking unauthorized hostname changes.
- Generating CSRs or calling issuance APIs with least-privilege credentials.
- Recording new versions/fingerprints while protecting private keys and chains.
- Deploying across environments/regions/replicas with canaries where needed.
- Checking trust, hostname/client identity, handshakes, and application health.
- Retiring old certificates/keys once consumers have safely switched.
- Emitting audit trails, metrics, alerts, and explicit `PARTIAL/UNKNOWN` states on failures.

### Prevent Automation From Self-Escalating Privileges

A renewal worker permitted to renew certificates for `invoice-api.billing.svc.cluster.local` **must never be able to mint a certificate for `global-admin.internal.example.test`** simply by editing a YAML manifest. The CA/issuer must enforce **requested identity and owner/namespace permissions**, even when the CSR is syntactically valid.

### Idempotency and Network Errors

If a CA issues a certificate yet the client times out, blind retries can mint duplicate certificates and complicate rotation. Track **request/operation IDs**, query prior results before retrying if supported by the CA, and reconcile existing certificates. Under eventual consistency, maintain **`ISSUED` yet undeployed** as a distinct state.

## 13. Zero-Downtime Deployment: Controlled Overlap

**Zero-downtime renewal** means services keep handling legitimate requests while endpoints transition to new credentials. Swapping files and restarting everything simultaneously cannot guarantee that.

A controlled rollout flow:

1. **Stage:** load new certificate/chain/key into secure storage without activating everywhere at once.
2. **Validate offline:** check metadata, algorithm, SAN, EKU, key match, and trust chain.
3. **Canary:** update a resilient endpoint/Pod/region and run TLS/mTLS handshakes plus functional tests.
4. **Progressive rollout:** update remaining replicas/regions while preserving required capacity.
5. **Reload/restart properly:** know whether the app hot-reloads certificates or needs rolling restarts.
6. **Observe:** inspect the certificate **actually presented by the endpoint** via fingerprint/serial and hostname—not just files on disk.
7. **Verify clients:** especially mTLS/partner clients holding the right trust stores/CAs.
8. **Close overlap:** remove old keys/certificates and old trust after the transition window, recording readback and audits.

### Do Not Retire Old Credentials Prematurely

If backends still serve a few clients migrating to a new issuer, immediately deleting the old CA/trust causes outages. Conversely, leaving **dual trust domains** active indefinitely widens impersonation surfaces. Overlaps require **end dates, success criteria, and owners**.

### Detecting Missed Endpoints

A load balancer may renew while backend Pods still serve old certificates. Multi-region clusters may serve mismatched certificates. Monitoring must measure **observed certificates per endpoint/region/instance**, including trusted internal paths, rather than checking **one DNS lookup** and declaring the entire system updated.

## 14. Kubernetes cert-manager Example: Certificate and Secret

In Kubernetes, **cert-manager** is a controller commonly used to manage certificate lifecycles via resources such as `Certificate`, `Issuer`, or `ClusterIssuer`. It is an **add-on solution**, not a mandatory built-in Kubernetes component.

An **illustrative** TLS server certificate example, assuming cert-manager is installed and an `Issuer` named `workload-ca` is securely governed in namespace `billing`:

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: invoice-api-tls
  namespace: billing
spec:
  secretName: invoice-api-tls
  duration: 2160h
  renewBefore: 360h
  privateKey:
    rotationPolicy: Always
  dnsNames:
    - invoice-api.billing.svc.cluster.local
  usages:
    - server auth
  issuerRef:
    name: workload-ca
    kind: Issuer
```

**Important notes:**

- `duration: 2160h` and `renewBefore: 360h` are **example values**; CAs may enforce separate limits or require different lifetimes. Never treat these as universal certificate standards.
- `privateKey.rotationPolicy: Always` requests new keys per supporting controller/version; always verify actual behavior and how workloads consume Secrets.
- `secretName` stores the certificate/key; **Kubernetes Secrets use base64 encoding for representation**, not encryption at rest by themselves. Protect via RBAC, etcd encryption-at-rest/KMS per infrastructure, and restricted read permissions.
- `issuerRef` is only a reference; the **`Issuer` must be created/configured separately** and authorized for the requested SANs/profiles.
- Services/Ingresses must **reference the right Secret** and reload certificates on change. An updated Secret does not guarantee the serving process automatically reloads it.
- If client authentication is required, **EKU, issuer, SAN, and trust policies must be configured appropriately** rather than using a `serverAuth` certificate as a default client identity.

### Checking Configuration and Status

Illustrative **read-only status commands**, run only on authorized clusters:

```bash
kubectl -n billing get certificate invoice-api-tls
kubectl -n billing describe certificate invoice-api-tls
kubectl -n billing get secret invoice-api-tls
```

`get secret` above displays only default metadata; **never export `tls.key` into logs/tickets**. A `Certificate` can read `Ready` while **the service still serves the old credential** due to missing reloads. Always verify live endpoint TLS handshakes rather than checking controller status alone.

## 15. OpenSSL Examples: Verifying Certificates and Endpoints

OpenSSL can **inspect certificate details** in authorized environments. The commands below are **read-only** and never create or print private keys:

```bash
# Certificate file supplied securely
openssl x509 -in cert.pem -noout -subject -issuer -serial -dates -fingerprint -sha256

# Check whether the certificate remains valid over the next 7 days
openssl x509 -in cert.pem -noout -checkend 604800

# Observe the certificate/chain presented by a TLS endpoint
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts
```

**Explanation:**

- `-checkend 604800` checks whether the certificate **expires within 604,800 seconds (7 days)** from execution time; it does not check chains, hostnames, revocation, or key matching.
- `s_client -showcerts` reveals the server-sent chain. **Merely seeing a chain or opening a TCP/TLS connection does not prove hostname/CA verification PASSED.** Evaluate verification results using proper trust bundles, hostnames, and policies.
- `-servername` sends **SNI** to select the right virtual host; omitting SNI may cause load balancers to serve a default certificate.
- Never place private keys into shell history, CI logs, or artifacts during testing.
- For mTLS, tests need an authorized client identity, trust store, and verification that **the server maps the client principal to the right scope**. Never treat a bare TLS handshake as proof of authorization.

A solid renewal check compares **`serial/fingerprint, SAN, issuer/chain, notAfter`** of the certificate **in storage** against the **certificate observed at the endpoint**.

## 16. mTLS: Renewing Client and Server Certificates

In **mutual TLS (mTLS)**, both sides present certificates. A failed renewal on one side causes rejections even when the other side remains valid.

Common scenarios:

| Scenario | Risk | Control |
| --- | --- | --- |
| New server cert, client lacks new CA trust | TLS handshake fails | Distribute trust bundles/rollover CA before switching issuers |
| New client cert, server mapping expects old subject | Client rejected | Update identity mapping per approved issuer/SAN/trust policy |
| Client cert expired, server cert valid | M2M outage | Monitor both workload client certs and server certs |
| Client cert has `serverAuth` without `clientAuth` | Violates client-auth policy | Issue exact EKU/profile |
| Valid client certificate yet revoked role | TLS handshake may PASS | API/PEP must still check entitlements and service lifecycle |
| Client key compromised | Adversary impersonates within trust window | Incident containment, key replacement, PKI revocation |

### Mapping Identity From Certificates

An mTLS backend can rely on SAN/URI, issuer, and trust domain to map a certificate to a **service identity**. **Never blindly trust an `X-Client-Cert` header sent from the Internet** unless a trusted proxy validates mTLS, strips untrusted headers, and forwards identity over a contract-protected channel.

If a renewed certificate gets a new serial yet **carries the same valid workload identity**, authorization should not hard-code the old serial unless **governed certificate pinning/allowlisting** is explicitly synchronized. Where trust policy mandates fingerprint pinning, roll over pin lists with deadlines and test before certificates change.

## 17. CA Rollover Differs From Routine Certificate Renewal

Replacing a **leaf certificate** within the same chain differs from replacing an **intermediate/root CA**. CA rollover can affect hundreds of clients and workloads at once.

A CA transition plan typically covers:

1. Inventory **all clients/partners/meshes/databases** trusting the old root/intermediate.
2. Define the new CA/trust domain and profiles, governing enrollment/issuance.
3. Distribute the new trust anchor to required clients before leaf certificates migrate.
4. Permit **controlled dual trust** during an appropriate transition window if policy allows.
5. Issue new certificates, deploy to canaries, then expand.
6. Verify chain validation, SAN, EKU, and handshakes across clients/regions.
7. Track un-migrated clients; address offline/legacy devices per plan.
8. Remove the old CA from trust stores once criteria are met; retire old certs/keys and archive evidence.

**Never simply swap `fullchain.pem` on the server** before clients trust the new root. **Never keep old CAs in trust stores indefinitely** "to avoid outages"; extended trust must be treated as a time-bounded, reviewed exception.

### Pinning and External Consumers

Some mobile/embedded clients or partner integrations pin **certificates, public keys, or CAs**. While rigid pinning is generally discouraged unless warranted, if deployed you must know **who pins what** before rotating keys—otherwise standards-compliant new certificates will still be rejected.

## 18. Public CAs, Internal CAs, and Service Mesh PKI

**Publicly trusted certificates** and **private certificates** differ in trust domains, permitted names, profiles, and policies.

- **Public CAs** suit public endpoints and clients relying on public trust stores; issuance/validation/validity follow CA rules and active industry requirements at issuance time.
- **Internal CAs** suit internal hostnames/mTLS/private trust domains; the enterprise governs root distribution, enrollment, auditing, CA keys, and revocation.
- **Service mesh PKI** automatically issues short-lived workload certificates; the mesh handles rotation and peer identity per trust domain.
- **Device CAs** handle hardware-bound device enrollment with requirements distinct from standard server certificates.

**No universal certificate lifetime** fits every certificate type, CA, and system. Public TLS certificate maximums evolve with ecosystem policies, so check CA/provider policies at deployment time rather than applying internal machine lifetimes to Internet certs or vice versa.

### Governing Trust Boundaries

`CA-issued` alone is insufficient: **which CA, which trust domain, which profile, which identity, and which scope**? If an internal root CA is trusted for too many purposes, a certificate issued under the wrong profile could be accepted unexpectedly. Separate issuers/profiles/trust domains by risk where appropriate.

## 19. SPIFFE/SPIRE and Short-Lived Certificates

In modern infrastructures, workloads can receive a **SPIFFE Verifiable Identity Document (SVID)** as an **X.509-SVID**. The SPIFFE identifier typically sits in a **URI SAN** under a trust domain, e.g., `spiffe://example.org/ns/billing/sa/invoice-api` (illustrative only).

**SPIRE** is a system that attests workloads and issues SVIDs based on registration/attestation and policies. Here, "certificate renewal" happens **very frequently** via the Workload API/agent; applications or proxies must support **hot reload/rotation**.

### Three Responsibilities to Separate

1. **Workload attestation:** platform proves the Pod/process/node satisfies registration policy.
2. **Issuance/renewal:** issuer delivers an SVID carrying the trust-domain-scoped identity.
3. **Authorization:** receiving service verifies whether the peer SPIFFE ID may invoke the specific action/resource.

**A valid SPIFFE ID never grants access to every API.** A workload from an accepted trust domain must still be constrained by RBAC/ABAC/PBAC at the destination.

### Movers in SPIFFE

If a workload moves namespaces or service accounts, identity mappings may change. Update registration policies and peer authorization rather than opening a wildcard `spiffe://example.org/*` just to make two environments work. When a service retires, remove registration/attestation bindings, stop new credential issuance per design, and account for remaining SVID lifetimes.

## 20. Certificate Renewal and Access Rights Are Not the Same

Certificates serve **authentication and trusted channel establishment**, whereas **entitlements and policies** determine allowed operations.

| Event | Impact on Certificate | Impact on Authorization |
| --- | --- | --- |
| Successful renewal | Identity retains a valid credential | **Does not automatically add roles** |
| Certificate nearing expiry | Must renew to avoid outage | Permissions do not vanish prior to relevant controls |
| CA trust change | Clients must accept new chain | RBAC/ABAC policies still check scope |
| Service Mover | May change SAN/trust/credential | Must recompute `toGrant/toRevoke/toKeep` |
| Service Retired | Block new issuance, revoke/retire keys/certs | Remove roles/direct grants/resource policies |
| Private key compromised | Replace key/cert; consider urgent revocation | May need temporary principal block at API/PEP |
| Human owner Leaver | Transfer governance and inspect credentials | Workload can stay `ACTIVE` if approved |
| Access review flags excess roles | Certificate may remain appropriate | Must revoke roles even while cert is unexpired |

**Never use renewal to expand scope.** If a new certificate changes SAN from `invoice-api` to `admin-api` without approval, that is an **identity change** requiring policy and ownership checks—not a harmless technical refresh.

## 21. Joiner: Registering Machine Identities and Issuing First Certificates

A **workload Joiner** process should start from an authoritative source such as a service registry, application onboarding, or device inventory. Control gates:

1. Record `serviceId`/workload ID, application owner, and backup owner.
2. Define environment, tenant, namespace, hostname/URI identity, and purpose.
3. Verify DNS ownership or appropriate workload attestation.
4. Approve certificate profile, issuer, SAN/EKU, and key policy.
5. Securely generate keys, CSR, or enrollment request.
6. CA issues certificate matching exact identity and validity.
7. Deploy credential via protected secrets manager/controller/PKI path.
8. Verify live server/client TLS/mTLS, trust chains, and endpoint identity.
9. Provision **separate least-privilege roles/entitlements**, never granting admin just because a cert exists.
10. Store inventory, owner, cert ID/serial/fingerprint, expiry date, and renewal triggers.

**Never accept a CSR for an arbitrary machine name** merely because the requester holds a CI/CD account. Issuer policy must bind the service to permitted SANs/domains/trust domains.

## 22. Mover: Changing Hostname, Owner, Environment, or Trust

A **machine identity Mover** can mean changing namespace, endpoint, owner team, CA, environment, or application function. Each impacts certificates differently.

| Event | Check for Certificates | Check for Entitlements |
| --- | --- | --- |
| Hostname change | Reissue with new SAN; evaluate overlap for old name | Do API/tenant mappings change? |
| Namespace/service account change | New URI/workload identity, attestation rules | Rebind RBAC/ABAC to new principal |
| Move dev → prod | Use prod-appropriate issuer/trust/profile | Never carry dev roles blindly into prod |
| CA change | Trust bundles and client compatibility | Policy-accepted issuers/trust domains |
| Owner team change | Transfer renewal responsibility, alerts, and key custody | Review service rights per new duty |
| Algorithm/key change | Test client compatibility and key match | Permissions unchanged by default |
| Data tenant change | SAN may stay unchanged | Enforce tenant/resource limits at PEP |

**Never renew an old certificate and call a Mover complete** if the workload remains authorized under old roles and tenants. Mover requires calculating **new desired entitlements**, handling trust/routing, and cleaning up residual access.

### Approving SAN Changes

When an application requests adding a wildcard DNS or wide URI SAN, review **blast radius**: the new certificate can authenticate more hostnames or identities. CA/policy should constrain requests by domain, namespace, service owner, and trust boundary.

## 23. Leaver/Retirement: Terminating Certificates and Residual Access

**Service retirement** does not mean letting certificates expire passively. A workload may retain tokens, private keys, service accounts, roles, or an unshut instance.

Layered process:

1. Service registry confirms `RETIRED`/`DISABLED` with version and effective time.
2. Halt issuance/renewal pipelines for the retired identity.
3. Remove deployment jobs, scheduled restarts, or controllers that could recreate old credentials.
4. Revoke/replace certificates and keys per PKI policy; process revocation if needed.
5. Remove workload trust/bindings/registrations at CA, mesh, federation, and API gateways.
6. Remove roles, RBAC/ABAC bindings, direct grants, secrets access, and service accounts where appropriate.
7. Handle residual sessions/tokens/temporary credentials per platform capabilities.
8. Verify endpoints reject the retired client identity and resources do not `Permit` old actions.
9. Archive audits, owner, reason, observed state, and `PARTIAL/VERIFIED` status.
10. Manage data/backups/logs per retention; never erase incident evidence.

### Human Owner Leaver vs. Service Leaver

If the certificate creator or PKI admin leaves while the service must keep running, **transfer ownership**, review the individual's PKI/secrets-manager permissions, rotate credentials they held per risk, and route alerts to the new owner. **Never blindly disable production certificates** merely because a former owner Left.

Conversely, when a workload **truly stops**, never let controllers renew certificates indefinitely just because the CA sees syntactically valid requests.

## 24. Certificate Revocation: Handling Untrusted Certificates

**Revocation** marks a certificate invalid **prior to `notAfter`**. Mechanisms and support vary:

- **CRL** (*Certificate Revocation List*): CA-published list of revoked certificates.
- **OCSP** (*Online Certificate Status Protocol*): protocol querying certificate status per supported mechanism.
- **Short-lived certificates:** shrink exposure windows, sometimes reducing or eliminating online revocation lookup reliance.
- **Trust/policy deny:** systems explicitly block specific issuers/subjects/serials/principals or remove role/credential bindings at applications where supported.

**Never claim "CA revoke ⇒ all clients reject immediately."** Some clients skip revocation checks, cache status, lose OCSP connectivity, or differ in fail-open/fail-closed behavior. For internal mTLS, know whether **actual verifiers** check CRL/OCSP or deny policies.

### When Private Key Compromise Is Suspected

1. Trigger **incident** procedures and scope impacted credentials.
2. Block dangerous permissions or isolate the workload if needed to curb impact.
3. Generate a **fresh key pair**; never reuse the suspected-compromised key.
4. Issue a new certificate per ownership/identity policy.
5. Cut over endpoints/clients and test.
6. Revoke the old certificate and handle trust/roles/sessions per system capabilities.
7. Investigate usage history, secret access audits, logs, and potentially exposed data.
8. Close only with evidence from CA, deployment, runtime, and residual privilege cleanup.

**Scheduled renewal is not a full compromise response.** It does not investigate prior impersonation, minted tokens, or exposed data.

## 25. Protecting Private Keys and Operational Secrets

The private key is the most sensitive part of a machine certificate. Controls:

| Area | Risk | Protection |
| --- | --- | --- |
| **Key generation** | Weak keys or poor entropy | Policy-approved algorithms/strengths and trusted libraries |
| **Storage** | World-readable key files, inadequately encrypted Secrets | HSM/KMS/TPM where supported, RBAC, and encryption-at-rest |
| **Distribution** | Keys sent via email, CI artifacts, logs, or tickets | Protected channels, secret references, never print contents |
| **Runtime** | Neighboring containers reading secret volumes | Minimal mounts, process isolation, filesystem permissions |
| **Backups** | Private key copies outliving rotation | Encrypted backups, restricted readers, retention limits |
| **Rotation** | Old keys retained indefinitely | Retire/zeroize where supported, control copies |
| **PKI operators** | Admin accounts capable of minting rogue certificates | PAM/MFA/SoD, protected CA signing keys, issuance audits |
| **Automated DNS validation** | DNS credentials holding zone-wide rights | Least-privilege scope and strong token protection |
| **Logs/tracing** | CSRs/responses leaking details; keys logged by mistake | Redaction and export controls |

**Never include private keys in test examples or audit reports.** To prove a certificate matches a key, use public-key matching or handshake tests—never dump key material into shared evidence files.

When using Kubernetes Secrets, **base64 is encoding, not security encryption**. Evaluate etcd encryption-at-rest/KMS, RBAC, ServiceAccounts permitted to read Secrets, CSI/secrets managers, and cluster access controls.

## 26. Testing Before, During, and After Renewal

An effective test plan covers **certificate correctness**, **deployment correctness**, and **authorization correctness**.

### Pre-Deployment

- New certificate carries exact SAN/URI for the right identity and environment.
- `notBefore`/`notAfter` fit current time, clocks, and policy.
- Issuer/chain trusted by all required consumers.
- KU/EKU/profile matches `serverAuth`/`clientAuth` or intended role.
- Public key matches the private key at the endpoint.
- Key algorithm, size, and TLS config supported by clients.
- CA policy prevented unapproved SAN/trust expansion.

### During Canary

- TLS/mTLS handshake succeeds from representative clients/meshes.
- SNI/hostname validation succeeds; inspect any errors before full rollout.
- Application genuinely serves the new certificate (verified by fingerprint/serial).
- **Authorized** requests still Permit within scope.
- **Unauthorized** requests still return Deny, especially across tenants/roles.
- Monitor handshake failures, latency, and error rates; roll back automatically per policy if needed.

### Post-Full Rollout

- All replicas/regions/LBs/backends serve the intended certificate.
- Trust rollover verified across required clients/partners.
- Old certificates/keys are absent from serving paths past the overlap window.
- Expiry monitoring targets the new live endpoint certificate.
- Inventory/CMDB/secret metadata and audits updated.
- No unintended permissions created and no JML-required authorizations missing.

**Testing `openssl x509 -in cert.pem` inspects only a file**, not what a reverse proxy serves. **A successful handshake** also fails to prove API authorization or tenant isolation.

## 27. Certificate Renewal Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| CR-01 | Certificate unexpired, not yet in renewal window | Do not rotate outside policy; keep monitoring |
| CR-02 | Certificate enters renewal window | Pipeline creates request for exact identity |
| CR-03 | CA issues cert with wrong SAN | Block deployment, alert error |
| CR-04 | Leaf has right SAN yet untrusted issuer | Canary fails |
| CR-05 | Leaf/chain misses required intermediate | Detect and fix chain |
| CR-06 | Server cert lacks `serverAuth` per verifier policy | Do not deploy |
| CR-07 | Client cert lacks `clientAuth` per verifier policy | mTLS rejected |
| CR-08 | Public key mismatches private key | Do not activate |
| CR-09 | Clock skew or `notBefore` in the future | Handshake failure caught |
| CR-10 | One region still serves old cert | Mark `PARTIAL` |
| CR-11 | Secret updated yet process did not reload | Runtime fingerprint mismatch; not `VERIFIED` |
| CR-12 | ACME DNS-01 challenge not yet propagated | Retry/backoff and alert |
| CR-13 | ACME rate limit/CA timeout | No infinite loop; sufficient renewal margin remains |
| CR-14 | Client pins old public key during key rotation | Canary/compatibility test catches issue |
| CR-15 | Intermediate/root CA changed | New trust rolled out beforehand |
| CR-16 | Client does not trust new root | Do not mark rollout successful |
| CR-17 | New mTLS server receives client cert yet mis-maps identity | Reject and flag policy issue |
| CR-18 | Valid cert yet service lacks entitlement | PEP Denies properly |
| CR-19 | Mover changes hostname/namespace | SAN/identity and role mappings updated |
| CR-20 | Human owner Leaver while service active | Transfer owner and alerts; never delete valid workload |
| CR-21 | Retired service controller tries to renew | Policy blocks issuance |
| CR-22 | Retired service retains access tokens/roles | Deprovision/deny and log residual risk |
| CR-23 | Private key exposed | Rekey, replace, incident, and revoke per policy |
| CR-24 | CA revokes yet client skips revocation check | Report risk; apply runtime deny/TTL controls |
| CR-25 | New certificate issued twice due to retry | Caught by idempotency/ledger and inventory |
| CR-26 | Rollout fails mid-way | Preserve service and `PARTIAL` state; safe rollback |
| CR-27 | Canary PASS yet backend node serves old TLS | Endpoint coverage test detects |
| CR-28 | Dev workload requests production hostname cert | Issuer authorization denies |
| CR-29 | Role/tenant expanded during renewal | SoD/ABAC/approvals block invalid scope |
| CR-30 | Old credential persists in backups/logs | Caught by secret inventory and retention |
| CR-31 | Readback from lagged replica | Wait/reconcile per consistency policy |
| CR-32 | Audit missing CA serial/deploy target | Evidence validation fails |
| CR-33 | Webhook certificate serves clients with distinct policies | Test from actual control plane |
| CR-34 | Automation lacks DNS secret permission, challenge fails | Clear error alert; never open wildcard admin |
| CR-35 | Due for renewal yet lacks service owner | Escalate; never issue to ambiguous identity |
| CR-36 | Service rejoins under old name | Never auto-restore trust/roles from prior lifecycle |

**Separate test outcomes:** certificate issuer/policy tests, deployment/TLS handshake tests, and **effective authorization/JML tests**. If legacy clients or offline devices cannot be tested, record `SKIPPED_UNSUPPORTED`/`EVIDENCE_GAP` rather than converting to `PASS`.

## 28. Renewal and Readback Workflow Pseudocode

The pseudocode below illustrates **control sequencing**, not an actual PKI product API.

```text
renewMachineCertificate(certRecord, sourceEvent):
    require trustedServiceRegistryEvent(sourceEvent)
    require currentLifecycleVersion(sourceEvent)
    service = serviceRegistry.resolveStableId(certRecord.serviceId)

    if service == MISSING_OR_AMBIGUOUS:
        return BLOCKED_IDENTITY_CORRELATION
    if service.status in [RETIRED, DISABLED]:
        return BLOCKED_SERVICE_NOT_ACTIVE

    policy = pkiPolicy.loadApprovedVersion(service.environment)
    require policy.authorizesCertificateProfile(service, certRecord)
    require policy.authorizesIdentifiers(service, certRecord.requestedSANs)
    require ownerAndApprovalRequirementsSatisfied(service, policy)

    current = certificateInventory.read(certRecord.certificateId)
    if not policy.shouldRenewNow(current) and not sourceEvent.requiresReissue:
        return NOT_DUE

    op = renewalLedger.createOrFindIdempotentOperation(
        serviceId=service.id, certId=current.id,
        policyVersion=policy.version, lifecycleVersion=service.version
    )

    keyRef, csr = protectedKeyProvider.prepareKeyAndCSR(
        service, policy, rotationRequired=policy.requiresRekey(current)
    )
    issued = ca.issueUnderApprovedIdentity(csr, policy.profile, op.id)
    require validateIssuedCertAgainstRequest(issued, csr, service, policy)
    renewalLedger.recordIssuedCertificate(op, issued, keyRef)

    for target in current.deploymentTargets:
        if serviceRegistry.currentVersion(service.id) != op.lifecycleVersion:
            return REEVALUATE_CURRENT_LIFECYCLE
        deploymentController.stageAndActivate(target, issued, keyRef)
        observed = tlsVerifier.observeServingIdentity(target)
        renewalLedger.recordTargetReadback(target, observed)

    results = verificationSuite.checkAllRequiredConsumers(
        service, issued, current.deploymentTargets
    )
    if results.allRequiredCertificateAndAccessChecksPass():
        inventory.recordNewActiveVersion(service, issued, results)
        retireOldMaterialWhenTrustOverlapAllows(current, policy)
        audit.recordVerifiedRenewal(op, results)
        return VERIFIED

    escalation.openPartialWithOwnerAndDeadline(op, results)
    return PARTIAL
```

Distributed systems face **races between service registry versions and CA signing or target deployment**, requiring **fencing/version checks, cancel/reconcile logic, and quarantining mis-issued credentials**. Never assume all targets update atomically in one transaction.

### Idempotency and Auditing

Each operation tracks `renewalOperationId`, `certificateId`, CA request/serial, source version, target deployment status, and observed fingerprint. If an attempt times out, the controller should read back issuance/target state before starting a new request wherever possible.

## 29. Monitoring, Alerting, and KPIs

Across thousands of machine certificates, monitoring must focus on **endpoint expiration risk** and **drift between issued and live served certificates**.

| KPI / Alert | Goal |
| --- | --- |
| **Certificates expiring within policy window** | Prioritized list of certs needing action by risk tier |
| **Unowned certificate count** | Certificates lacking owner/backup owner |
| **Renewal issuance success rate** | CA/validation/CSR success vs failure |
| **Deployment verification success rate** | Whether every target activated the new certificate |
| **Observed vs expected fingerprint drift** | Nodes/regions continuing to serve old certificates |
| **TLS/mTLS handshake failure rate** | Detects chain, SAN, EKU, trust, or clock errors |
| **Remaining validity at deployment completion** | Confirms adequate margin ahead of actual expiry |
| **Private key rotation compliance** | Whether certs requiring rekeying rotated keys |
| **CA chain transition progress** | Share of clients/partners trusting new issuer/root |
| **Revoked/retired identity residual access** | Retired services with usable certs/roles/credentials |
| **Exception and `PARTIAL` backlog** | Incomplete renewals with owners and deadlines |
| **Manual emergency renewal count** | Frequency of automation falling short |
| **Certificate inventory coverage** | Endpoints observed vs expected population |
| **Workload identity ownership freshness** | Whether owners and source versions remain current |

### Alerts Must Reach Real Recipients

An unowned certificate or one owned by a Leaver is an **operational risk**. Route alerts to active service owners, backup owners, platform/PKI on-call, or escalation boards. Never hard-code departed employees' emails; pull owners from authoritative sources.

**Do not send alerts only once a certificate has already expired.** Combine early alerts, retry budgets, and emergency intervention capability. For ultra-short-lived certificates, use aggregated metrics and failure thresholds instead of emailing on every rotation.

## 30. Audit Trail and Renewal Completion Evidence

Solid renewal evidence enables tracing **from the approved service down to the live served certificate**.

| Evidence Group | Fields to Retain |
| --- | --- |
| **Ownership** | Service ID, owner/team, backup, lifecycle status/version |
| **Approval/policy** | Profile, permitted SANs/subjects, related roles, policy version |
| **Key lifecycle** | `KeyRef`, algorithm, rotation event; never store private keys |
| **Issuance** | CA/issuer, CSR request reference, serial, fingerprint, `notBefore`/`notAfter` |
| **Deployment** | Target/region/replica IDs, secret/config version, activation time |
| **Handshake** | Test time, hostname/URI, expected peer, chain validation, result |
| **Authorization** | Client identity, in-scope action/resource tests, Permit/Deny |
| **Rollover** | Old/new cert mapping, overlap interval, trust-store transition |
| **Decommission** | Old cert/key retirement/revocation and readback |
| **Exception** | Targets still holding old cert, owner, deadline, and mitigations |
| **Integrity** | Evidence artifact references, access controls, and hashes where applicable |

**Never export private keys, CSRs containing unnecessary sensitive info, bearer tokens, or full Secret YAMLs** into evidence packages. Fingerprints/serials provide verification traceability while still respecting data classification and access limits.

### Do Not Conflate Three Success Levels

1. **Issuance completed:** CA issued the new certificate.
2. **Deployment completed:** endpoints updated/reloaded and serve the new certificate.
3. **Security verification completed:** client trust, hostname/workload mapping, action-level authorization, and old credentials handled per policy.

Level 1 alone **does not protect a service from outage when the old certificate expires**. For offline devices that cannot be probed directly, document limits and remediation plans instead of fabricating a `VERIFIED` mark.

## 31. End-to-End Scenario: Invoice API Renews Certificate Before Expiry

An enterprise runs `invoice-api` in Kubernetes namespace `billing`. Ingress serves HTTPS and the mesh enforces internal mTLS. Billing Platform owns the app, an internal CA issues TLS certs, cert-manager manages part of the certificate lifecycle, and service data permissions live in API and database RBAC/ABAC.

### Phase A — Joiner

Service registry records `serviceId=svc-invoice-api`, production environment, owner, and DNS endpoint. Platform creates a Kubernetes ServiceAccount with required roles; PKI issues a `serverAuth` certificate with the right SAN. Operations verifies chain, SNI, handshake, and that the PEP Permits only assigned actions.

### Phase B — Entering Renewal Schedule

The ingress certificate enters its renewal window. The controller verifies the service stays `ACTIVE`, SAN still belongs to `billing`, and profile/issuer remain valid. A new certificate is issued with a fresh key per policy, carrying a new serial/fingerprint and later `notAfter`.

**At this point it is only `ISSUED`**: Pods may still serve the old certificate.

### Phase C — Canary Reload Failure

The controller updates the Secret in staging, yet one Pod uses a startup volume copy without hot-reloading. Inspecting the Secret file shows the new certificate; running `s_client` against the Pod endpoint reveals the old serial. The system records `DEPLOYMENT_PARTIAL`, performs a controlled rolling restart, and re-verifies every replica.

**Lesson:** verify **the certificate presented on the wire**, not merely updated storage resources.

### Phase D — mTLS Client Lacks Trust in New CA

Concurrently, the organization rotates an intermediate CA. One batch client lacking the updated trust bundle rejects connections even though the new certificate has the right SAN and validity. PKI rolls out the new trust bundle to the batch client, verifies canary handshakes, then expands deployment. The old CA stays during a bounded overlap window and is removed on schedule.

### Phase E — Owner Mover and Leaver

A former caretaker transfers teams and later resigns. HRIS events update the **human identity**, while the service registry transfers `invoice-api` ownership to an active team/backup owner. Certificates must keep renewing because the production service still runs. However, personal access to the CA, DNS automation, and Kubernetes Secrets must be reviewed and revoked.

### Phase F — Proving Completion

PKI logs issued certificate serial/fingerprint and CA/profile/version; platform logs deployment target list, secret version, SAN/chain handshakes, and runtime checks. Verification confirms every region/Pod serves the new certificate, old keys retired per policy, internal callers still succeed, and unauthorized roles/tenants still receive `Deny`.

### Phase G — Future Service Retirement

When `invoice-api` is replaced, the service registry triggers retirement. IAM halts certificate renewals, removes trust/bindings and service account permissions, handles tokens/sessions/credentials, and verifies runtime rejection of the retired principal. GitOps controllers are blocked from recreating revoked Secrets/roles.

**Scenario conclusion:** Certificate renewal is a **workload authentication, deployment, and lifecycle governance workflow**, not merely extending an expiration date in a PKI portal.

## 32. Common Mistakes

**1. "CA reports Issued so we're done."** Must still deploy, reload, and verify live endpoints.

**2. "New certificate automatically invalidates the old private key."** Reusing keys or failing to retire copies leaves risk intact.

**3. "Renewal always creates a new key."** Depends on product/policy; confirm rekeying actually happened.

**4. "Unexpired certificate definitely works."** SAN, issuer, chain, EKU, trust, hostname, or revocation could be wrong.

**5. "Only checking `tls.crt` in the Secret."** Pods/proxies may still serve the old certificate.

**6. "Testing one representative hostname covers all regions."** Multiple endpoints/replicas can be configured differently.

**7. "Renew leaf and swap CA immediately."** Clients need the new chain/trust domain rolled out on plan.

**8. "Passing mTLS handshake proves all API permissions are valid."** Authentication never replaces RBAC/ABAC/PBAC authorization.

**9. "Service owner resigned so delete production certificates."** Transfer ownership and assess credentials first; the service may remain `ACTIVE`.

**10. "Service retired—just let the certificate expire."** Block new issuance, revoke trust/roles/tokens, and check residual access.

**11. "One X.509 certificate works for every purpose."** KU/EKU and identity policies must match.

**12. "New fingerprint means every client trusts the new CA."** Verify trust stores/chains from real consumers.

**13. "CRL/OCSP revocation takes effect instantly on all clients."** Behavior depends on verifiers and caching/policies.

**14. "Using DNS-01 justifies giving zone-wide DNS tokens."** Validation credentials must be tightly scoped and protected.

**15. "Certificate issuance logs suffice for auditing."** Must reconcile targets, handshakes, and old key/trust retirement.

**16. "No certificate means the workload has no machine identity."** Many workloads use managed identities, OIDC federation, or other credentials; govern every authentication path.

## 33. Certificate Renewal Implementation Checklist in Machine Identity

1. **Inventory:** does every certificate have service ID, issuer/serial, SAN/EKU, `notAfter`, fingerprint, target list, and owner?
2. **Authoritative source:** does the CA/issuer issue only identities and SANs permitted by service registry/policy?
3. **Profiles:** are certificates issued for exact TLS server, mTLS client, device, or signing roles without credential misuse?
4. **Renewal schedule:** does lead time cover CA validation, deployment, retries, full verification, and incident buffer?
5. **Automation:** does the controller enforce idempotency, operation ledgers, backoff, and alerts rather than infinite retries?
6. **Private keys:** are keys rekeyed per policy, protected via HSM/TPM/secrets manager, and kept out of logs?
7. **CSRs:** are public keys, SAN/URI, DNS, and enrollment rights verified by a trusted issuer?
8. **Trust chains:** are roots/intermediates and client trust stores accurate and checked from consumers?
9. **ACME:** do HTTP/DNS/ALPN challenges fit infrastructure, with scoped DNS/API credentials?
10. **SAN/EKU:** do verifiers genuinely check hostname/workload identity and purpose-accurate EKU/profiles?
11. **Deployment:** are all in-scope ingresses, LBs, gateways, backends, VMs, Pods, regions, and partner endpoints updated?
12. **Reload:** does the app hot-reload or need rolling restarts, and have on-wire fingerprints/serials been checked?
13. **Canary:** are handshake/functional checks and safe rollbacks configured without falling back to fail-open?
14. **CA rollover:** is new trust prepared early, with bounded old/new overlap and a removal plan?
15. **mTLS:** are both client/server certs, issuer/SAN mappings, and post-handshake authorization verified?
16. **Service mesh/SPIFFE:** are workload identity, trust domains, SVID rotation, and peer policies properly linked?
17. **IdP/SSO:** is human authentication separated from machine cert lifecycles without assuming browser logout revokes certs?
18. **SCIM/Service accounts:** are account/group deprovisioning and cert/key/trust revocation tracked independently?
19. **RBAC/ABAC:** does renewal never expand roles/tenants/actions, with runtime PEP enforcement?
20. **Joiner:** are new services registered, owner-verified, and issued certificates on the right date/subject?
21. **Mover:** do name/environment/owner/issuer changes update SAN, trust, roles, and key lifecycles?
22. **Human owner Leaver:** is ownership transferred and the leaver's PKI/secret access revoked without breaking live services?
23. **Service Leaver:** are renewals stopped, certificates/trust/credentials/roles revoked, and residual access blocked?
24. **Compromise:** is there a rekey, revoke, isolation, audit, and notification playbook rather than simple renewal?
25. **Monitoring:** are expiry alerts, observed-vs-expected drift, handshake failures, unowned certs, and `PARTIAL` states tracked?
26. **Consistency:** do certificate and target readbacks record observation timestamps and handle replica lag/timeouts?
27. **Evidence:** are CA serials/fingerprints, policy/CSR refs, deploy versions, handshakes, and retirement proofs archived?
28. **Privacy:** are logs/evidence free of private keys, access tokens, DNS credentials, and unnecessary PII?
29. **Testing:** do tests cover wrong SAN/chain/EKU, cross-tenant, old clients, old regions, owner Leaver, and service retirement?
30. **Completion:** is `VERIFIED` marked only when issuance–deployment–trust/authorization–old-credential retirement all meet criteria?

**Certificate renewal is a continuous lifecycle of machine credentials.** Secure designs synchronize **identity/SAN, CA policy, private keys, automated issuance, rollout to every usage point, trust-chain validation, and runtime evidence**. Integrated with **Joiner–Mover–Leaver, service ownership, IdP/SSO, SCIM, RBAC/ABAC, PAM, auditing, and deprovisioning**, organizations prevent TLS expiry outages while reducing the risk of **retired workloads' certificates, keys, or permissions remaining usable**.
