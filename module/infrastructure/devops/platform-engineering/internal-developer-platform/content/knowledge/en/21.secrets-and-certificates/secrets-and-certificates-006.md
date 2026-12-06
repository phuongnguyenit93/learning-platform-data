# Managing Certificates, Keys, and Connection Identities Across Their Lifecycle

## 1. Certificates, Keys, and Connection Identities Are Lifecycle Assets

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product enabling developers to self-create services, provision resources, and deploy along standardized paths (*golden paths*). A new application may be scaffolded from a software template, registered in the service catalog, given a database, wired with a secret binding, and deployed via a self-service API. For services to communicate securely, the platform must also manage **digital certificates, cryptographic keys, and connection identities** throughout their entire lifecycle.

Consider an **orders-api** service calling a payments service over HTTPS and connecting to PostgreSQL. It may need:

- A workload identity proving it is `orders-api` staging.
- A TLS server certificate if the service accepts incoming HTTPS connections.
- An mTLS client certificate if partners or target services require mutual authentication.
- Corresponding private keys, protected and used strictly within scope.
- A CA/trust bundle to verify peer identities.
- Dedicated database credentials or tokens for data access.
- Workflows to renew, rotate keys, revoke, and verify every replica adopted the new version.

These assets relate closely yet are not identical. A **certificate** binds a public key to an identity and is signed by an issuer. A **private key** is secret material proving key ownership or performing cryptographic operations. A **workload identity** identifies a workload within a trust domain. A **connection identity** is what a peer observes on a specific connection, proven via a certificate, token, or other mechanism.

An issued certificate does not guarantee the application is using it. A private key inside an HSM does not automatically ensure valid signing authorization. A valid workload identity does not automatically grant permission to call every service. Lifecycle management must connect **issuance, distribution, trust, usage, renewal, rotation, revocation, and retirement** to owners, policies, and runtime evidence.

### Learning Objectives

After this lesson, learners can:

1. Distinguish certificates, public/private keys, CAs, trust bundles, workload identities, and connection identities.
2. Design inventory and ownership for certificates/keys by service, environment, and purpose.
3. Describe PKI hierarchy, certificate profiles, CSRs, SANs, key usage, and trust chains.
4. Choose how to generate, store, and use keys matching workloads, KMS/HSM, and runtime.
5. Automate issuance, renewal, rotation, revocation, and connectivity verification.
6. Explain TLS/mTLS handshakes and peer verification requirements.
7. Handle certificate expiry, key compromise, CA rollovers, and outages.
8. Integrate lifecycle management into the IDP's service catalog, templates, self-service APIs, observability, and SLOs.

## 2. Distinguishing Cryptographic Assets and Identities

### 2.1. A Certificate Is Not a Private Key

| Component | Contents | Can Be Public? | Management Approach |
| --- | --- | --- | --- |
| **Public key** | Public half of a keypair | Usually distributable | Bound to certificate/identity and algorithm |
| **Private key** | Secret half used to sign or decrypt per algorithm | No | Keystore, workload secret store, KMS/HSM; narrow usage rights |
| **X.509 certificate** | Public key, subject/SAN, issuer, validity, extensions, CA signature | Distributable per purpose | Inventory, validation, renewal, revocation |
| **CSR** | Certificate request, public key, requester-proposed subject/SAN | Not secret by default | Check ownership and profile before signing |
| **CA certificate** | Public certificate of a CA used to verify chains | Usually distributed to trust stores | Manage trust anchors and rollovers |
| **CA private signing key** | Key used to sign certificates | Strictly never exported casually | HSM/CA boundary and proper dual control |
| **Trust bundle** | Set of CA certificates trusted by clients | Distributable, yet changes carry high impact | Versioning, review, rollout, and rollback |
| **Key handle/reference** | Key identifier inside KMS/HSM | Storable per permissions | Grants no inherent rights; separate auth for crypto ops |
| **Workload identity** | Runtime-authenticated workload identity | Scoped metadata | Identity provider/broker, trust domain, audience, TTL |

An X.509 certificate generally holds no private key. However, bundle files like **PKCS#12/PFX** may contain both the certificate and private key; PEM files can also hold private keys. Classify by actual contents, never by filename or extension.

### 2.2. Connection Identity Is the Result of Trust

In TLS, the server typically proves identity to the client using a certificate. In **mutual TLS (mTLS)**, the client also presents a certificate for server authentication. A peer must not trust merely because a certificate exists or was signed by any CA; it must verify:

- Chain leading to a configured trust anchor.
- Certificate validity window.
- Matching hostname or SAN.
- Key usage / extended key usage matching role.
- Revocation status or validity semantics per deployment model.
- Authorized identity/claims inside the application authorization layer.

**TLS authentication is not application authorization.** A client certificate may prove the client is `payments-worker`, yet policy still decides which endpoints or actions that workload may invoke.

### 2.3. Workload Identity Differs from Service Name in the Catalog

The service catalog may record `service_id` as `orders-api`, yet that string is only metadata. Runtime identity must be issued or verified by a trusted source, such as:

- Cloud workload identity federation.
- Kubernetes service accounts bound to an identity provider.
- SPIFFE/SPIRE or a controlled workload identity broker.
- Certificate-based workload identities within an internal trust domain.

Never trust a client-asserted `X-Service-Name` header without cryptographic proof. The IDP may consult the service catalog for owners/policies, yet **principals must be independently authenticated**.

### 2.4. One Asset Has Multiple Identity Contexts

A service can hold:

- Repository/pipeline identity.
- Running workload identity.
- Application-layer service identity.
- TLS server identity for inbound connections.
- TLS client identity when calling other services.
- Database user identity.

Never merge all of these into one certificate or one broad service account. Separating identities by purpose limits blast radius and lets you revoke individual connection paths during incidents.

## 3. PKI and Trust Hierarchy

**Public Key Infrastructure (PKI)** is the combination of policies, roles, procedures, and cryptographic systems used to create, issue, distribute, verify, renew, and revoke certificates. An IDP may integrate internal PKI, public CAs, or cloud certificate services, yet still must specify **who can request which certificate type and who can use which keys**.

### 3.1. Root CA, Intermediate CA, and Issuers

Common hierarchical model:

~~~mermaid
flowchart TD
    R[Offline Root CA / Trust Anchor] --> I1[Intermediate CA - Production]
    R --> I2[Intermediate CA - Non-production]
    I1 --> S1[Service TLS Issuer]
    I1 --> C1[Workload mTLS Issuer]
    I2 --> S2[Staging Issuer]
    S1 --> A[orders-api production certificate]
    C1 --> B[payments-worker production certificate]
    S2 --> D[orders-api staging certificate]
~~~

Root CAs are strictly protected and rarely sign leaf certificates directly. Intermediate CAs separate environments or purposes, limiting damage if an issuer is compromised. Real hierarchies can be more complex and require client-compatible trust paths.

### 3.2. Trust Anchors and Certificate Chains

A leaf certificate is verified through intermediate certificates up to a trust anchor installed in the client. Chain distribution must preserve order and the right CAs; a cryptographically valid signature still fails verification if:

- The trust anchor is absent from the trust store.
- An issuer/intermediate certificate is missing or mismatched.
- The certificate is expired or not yet valid.
- The SAN does not match the hostname or service identity.
- Key usage/EKU does not match client/server role.
- Algorithm/key size violates current policy.
- Revocation status fails under policy.

### 3.3. Separating Trust Domains and Environments

Staging certificates should never be accepted as production identities where environments require strict isolation. Separate by:

- Trust domains/issuers for development and staging.
- Production issuers/profiles with stricter review conditions.
- Certificate purpose: server TLS, client mTLS, signing, device identity.
- Namespaces/clusters/accounts or tenants.
- Permitted SAN patterns and lifetimes.

A shared CA can serve multiple environments if policies, name constraints, issuer profiles, and authorization are tightly enforced. Merely labeling aliases `staging` or `prod` in the catalog creates zero cryptographic isolation.

### 3.4. Trust Bundles Are Lifecycle Assets

Clients need trust bundles to verify peers. Adding or removing a CA can affect many services simultaneously. Thus trust bundles require:

- Clear owners and issuance sources.
- Versions, checksums/fingerprints, and change history.
- Chain compatibility checks before rollout.
- Cohort-based distribution to clients/clusters/agents.
- Tracking which clients received the new version.
- Overlap and rollback plans during CA rollovers.

Never swap an organization-wide trust anchor in one manifest edit without assessing blast radius. Changing trust bundles can cause outages or inadvertently widen trust if unexpected CAs are included.

## 4. Certificate Profiles: Defining What a Certificate May Represent

A **certificate profile** is the rule set for a certificate type: subject/SAN, key algorithm, key usage, extended key usage, TTL, issuer, name constraints, and approval requirements.

### 4.1. Key Fields

| Field / Extension | Meaning | What to Verify |
| --- | --- | --- |
| Subject | Identity recorded in certificate | Never rely on alone when SAN is the verification standard |
| Subject Alternative Name (SAN) | Attested DNS/IP/URI/other names | Requester owns/is authorized to represent SAN |
| Issuer | Issuing CA | Within permitted trust path |
| Not Before / Not After | Validity window | TTL matches profile and renewal window |
| Key Usage | Permitted cryptographic operations | Digital signature, key encipherment, key agreement, etc. per algorithm/purpose |
| Extended Key Usage (EKU) | TLS client/server or other purpose | Never grant broader usage than needed |
| Basic Constraints | CA vs. end-entity | Leaf certificates must never carry CA authority |
| Signature algorithm | Algorithm used by CA to sign | Meets cryptographic policy |
| Public key algorithm/size | Algorithm and key length | Meets current standards |

### 4.2. SANs Are a Critical Identity Control

For TLS servers, clients typically verify hostnames against DNS/IP SANs. For workload mTLS, URI SANs often represent identities in a trust domain depending on the system. Requesters must never pick arbitrary SANs and obtain certificates from an overly broad issuer.

Illustrative profile example:

~~~yaml
profile: internal-service-mtls
issuer: workload-intermediate-production
subject_alt_names:
  uri_prefix: spiffe://corp.example/ns/
  allowed_namespace: orders
key:
  algorithm: ECDSA
  curve: P-256
usage:
  extended_key_usage:
    - clientAuth
validity:
  maximum_ttl: 24h
approval:
  mode: owner_and_policy
~~~

This is a policy example, not a specific CA configuration. Trust domains, key algorithms, TTLs, and SANs must follow organizational crypto policies.

### 4.3. Avoid Issuing Over-Permissive Certificates

Certificates carrying both `clientAuth` and `serverAuth`, wildcard SANs, or excessive lifetimes expand blast radius. If a service only needs client mTLS, restrict the profile to that usage. When a workload serves distinct endpoints, consider dedicated certificates per identity/purpose instead of broad wildcards.

### 4.4. A CSR Is a Request, Not Verified Fact

A Certificate Signing Request (CSR) carries a public key and requester-proposed subject/SAN fields. Issuers must check:

- Who is the principal submitting the CSR?
- Which service/owner is permitted to request?
- Is the SAN within owned scope?
- Do the profile and environment permit it?
- Do the public key and algorithm meet policy?
- Is approval bound to target and validity window?

Never sign a CSR verbatim simply because its self-signature is valid. That signature proves only that the requester possesses the private key matching the CSR's public key—**not that the requester owns the claimed hostname or service identity**.

## 5. Generating and Protecting Private Keys

Private keys demand higher protection than public certificates. How keys are generated and where they are held determine whether the system prevents copying, misuse, or outliving workloads.

### 5.1. Generating Keys in the Right Place

Common options:

| Generation Method | When Appropriate | Risks / Checks Needed |
| --- | --- | --- |
| **Inside workload or host** | Workload needs local private key in adequately secured env | Memory, filesystem, backups, images, crash dumps, operator perms |
| **Inside agent/sidecar** | Trusted agent generates key/CSR and places key in keystore/runtime | Agent identity, socket permissions, volumes, lifecycle, compromise boundary |
| **KMS/HSM generated key** | Key must be non-exportable or used for signing/crypto ops | API authorization, key policy, region/availability, audit |
| **External CA / managed PKI** | Organization uses service issuer and automates issuance | Trust, requester auth, API credentials, CA policy, service dependency |

No single method fits every key. A TLS server certificate may need a private key loaded into a proxy; a signing key fits better inside an HSM exposing only signing operations. Weigh **algorithms, latency, availability, exportability, runtime support, and threat model**.

### 5.2. Key Generation Principles

- Use a trusted platform's cryptographically secure random number generator.
- Select algorithms/key sizes/curves per crypto policy and compatibility.
- Never derive private keys from passwords or guessable strings.
- Never share one private key across workloads outside the same trust boundary.
- Avoid generating keys in build stages and packing them into images.
- Restrict file/keystore read permissions and key-operation permissions.
- Define backup/recovery only if key class and policy allow; never auto-copy every key into backups.
- Store metadata on key owner, purpose, algorithm, creation time, and rotation state.

### 5.3. Non-Exportable Private Keys

KMS/HSM can retain private keys and allow workloads to call operations like sign, decrypt, or key agreement. This lowers raw-key exposure risk yet **does not eliminate key usage risk**.

If a principal can sign any arbitrary payload with a production signing key, it can forge valid tokens/artifacts/signatures without ever reading the private key. Restrict:

- Which principals may call the operation.
- Operation type, key ID, and algorithm.
- Payload/digest or context where services support constraints.
- Environment and artifact/release scope.
- Quotas/rate limits, approvals, and audits.

### 5.4. Keep Private Keys Out of Metadata-Only Systems

Never store key material in:

- Service catalogs and template parameters.
- Git repositories, pull requests, Helm values, and deployment manifests.
- Dockerfiles, image layers, build caches, and artifacts.
- CI job outputs, environment dumps, and workflow history.
- Logs, traces, metrics, support tickets, or notifications.

If an app needs a private key at runtime, use a controlled keystore or secret delivery mechanism. If it only needs to sign, consider KMS/HSM crypto operations instead of key export.

## 6. Storing and Using Keys: KMS, HSM, Keystores, and Runtime

### 6.1. Choosing Storage by Need

| Storage Location | Usage | Required Controls |
| --- | --- | --- |
| OS keystore/TPM | Keys bound to host or device | Host admin controls, hardware trust, backup/recovery |
| Container/Pod volume | Key files mounted to runtime | Volume permissions, node isolation, rotation, cleanup |
| Secret manager | Lifecycle-managed private keys | Workload identity, read scope, TTL, audit |
| Cloud KMS | Key handles and crypto APIs | IAM key policy, service identity, region/availability |
| HSM | Hardware-protected keys | Operator roles, quorum/dual control, backup ceremony |
| Service mesh identity agent | Short-lived workload certificates | Agent trust, workload attestation, socket/file access |

Never pick an HSM solely because it sounds safer. High-rate TLS handshakes require understanding HSM/engine integration, latency, and HA. If choosing key files, control nodes/Pods and copying paths.

### 6.2. Separating Key Management from Key Usage

Distinguish these actions:

- `key:create/generate`.
- `key:read/export` (if permitted).
- `key:use/sign/decrypt`.
- `key:rotate/version`.
- `key:disable/revoke/delete`.
- `policy:edit` and `key:admin`.

A service operator may request certificates or inspect status without exporting private keys. A workload may use a key to sign a specific payload class without editing key policies or creating new keys.

### 6.3. KMS/HSM Operational Dependencies

If workloads hit KMS on every request, outages or rate limits directly impact availability. Design:

- Multi-zone/region strategy matching key semantics and data regulations.
- Quotas/rate limits and latency budgets.
- Retries/backoff and circuit breakers.
- Caching public certificates/chains where valid; never cache private keys carelessly.
- Runbooks when keys are disabled/revoked.
- Backup/recovery and periodic restore/availability testing by key class.

Never build an ad-hoc fallback exporting private keys to plaintext files just because KMS is unreachable. Establish HA/DR architectures and decision records upfront.

### 6.4. File Permissions and Runtime Hardening

When private keys must exist as files:

- Only the needing process/UID may read them.
- Directories/volumes must not mount broadly to unrelated containers.
- Avoid writing into writable container layers unnecessarily.
- Restrict exec/debug/node access.
- Avoid dumping environments, filesystems, and memory in routine support.
- Support key reload/reopen upon rotation.
- Handle old files, volume snapshots, and node caches per policy.

Setting `0600` permissions is only one piece; check who controls ownership, nodes, container runtimes, CSI drivers, and backups.

## 7. Automated Certificate Provisioning

An IDP can expose certificate journeys via portal, CLI, or templates. Developers declare **intended purpose and attested identity**; the system checks ownership/policy, generates keys/CSRs per profile, and asks the issuer for certificates.

### 7.1. Standard Issuance Journey

~~~mermaid
sequenceDiagram
    participant Dev as Developer / Service Owner
    participant IDP as IDP Self-service API
    participant IAM as Identity and Policy
    participant Agent as Workload Key Agent
    participant CA as PKI Issuer
    participant Runtime as Workload Runtime
    Dev->>IDP: Request certificate profile and identity
    IDP->>IAM: Verify requester, owner, environment, SAN scope
    IAM-->>IDP: Allow or require approval
    IDP->>Agent: Request key/CSR for verified workload
    Agent->>CA: Submit CSR and authenticated request
    CA->>CA: Validate profile, SAN, key and issuer policy
    CA-->>Agent: Certificate chain and metadata
    Agent->>Runtime: Install certificate/key through protected path
    Runtime-->>IDP: Report status and handshake verification
    IDP-->>Dev: Status, expiry and next action
~~~

This diagram is a reference model. For non-exportable keys, generation may happen inside an HSM while the issuer sees only the public key/CSR. With agent-based issuance, private keys remain inside the agent/keystore without traversing the control plane.

### 7.2. Self-Service API Inputs

A request may carry:

- Service ID and environment.
- Certificate profile, purpose, and consumer workload identity.
- SAN/hostname/URI within permitted bounds.
- TTL or renewal policy within profile limits.
- Owner and change/request reference when needed.

Never allow callers to freely specify arbitrary issuers, root CAs, key usages, wildcard SANs, or TTLs exceeding the profile. Policy must govern privileged attributes.

### 7.3. Verifying SAN Ownership

The issuer or IDP must confirm the requester is authorized to represent:

- DNS names/domains.
- IP addresses if permitted by profile.
- URI identities within a trust domain.
- Service account/namespace/cluster mappings.
- `clientAuth`/`serverAuth` purposes.

A cryptographically valid CSR never replaces ownership checks. A certificate holding an unauthorized SAN can impersonate another service even if its private key is tightly protected.

### 7.4. ACME and Automation Protocols

**ACME (Automatic Certificate Management Environment)** is a common protocol automating certificate issuance/renewal, particularly for domain validation use cases. It cuts manual work yet still requires:

- Account identities and order-creation permissions.
- Controlled challenge methods.
- Domain/hostname ownership validation.
- Rate limits and renewal scheduling.
- Account key protection.
- Verification that issued certificates match profiles/issuers.

ACME alone does not solve all internal workload mTLS. For workload identities, SPIFFE/SPIRE or identity-attested certificate services may apply depending on the trust model.

### 7.5. SPIFFE/SPIRE and Workload Identity

SPIFFE defines how to represent workload identities inside a trust domain; SVIDs prove identity, including X.509-SVIDs for mTLS. SPIRE is one implementation providing attestation and issuing SVIDs to workloads.

This model delivers short-lived certificates to workloads without developers storing private keys or long-lived bootstrap tokens. Still, you must secure:

- SPIRE server/agents and node attestation.
- Registration entries and selectors.
- Trust domains, audiences, and identity paths.
- Sockets/endpoints workloads use to fetch SVIDs.
- Registration editing and impersonation protections.
- Renewal, rotation, and trust bundle distribution.

Never treat a certificate's URI identity as complete authorization. Target services still enforce policies defining which identity may invoke which APIs.

## 8. TLS and mTLS: Verifying Live Connections

### 8.1. TLS Server Authentication

In a typical HTTPS connection:

1. Client initiates TLS handshake and negotiates protocol version/cipher.
2. Server presents its certificate and required chain.
3. Client validates chain, validity, hostname/SAN, usage, and trust policy.
4. Server proves possession of the matching private key during the handshake.
5. Both sides establish session keys per protocol.
6. Application proceeds with HTTP/API authorization.

TLS 1.3 handshake mechanics differ from TLS 1.2; do not treat these steps as a fixed packet sequence. What matters is that clients **verify certificates and server identities**. Disabling hostname verification or trusting arbitrary self-signed certificates defeats peer authentication.

### 8.2. Mutual TLS

In mTLS, the server also requests a client certificate. The server verifies the client's chain and identity against its trust domain, after which application policy governs permissions. mTLS strengthens service-to-service trust, yet certificates must never become unbounded access passes.

~~~mermaid
sequenceDiagram
    participant Client as orders-api
    participant Server as payments-api
    Client->>Server: ClientHello
    Server-->>Client: Server certificate and proof
    Client->>Client: Validate chain, SAN, expiry and trust
    Server-->>Client: Request client certificate
    Client->>Server: Client certificate and proof
    Server->>Server: Validate client identity and policy
    Server-->>Client: Handshake success or reject
    Client->>Server: Application request
    Server->>Server: Authorize service action
    Server-->>Client: Application response
~~~

### 8.3. Checks Never to Skip

- Complete trust chain leading to the right trust anchor.
- SAN matching expected hostname or workload identity.
- Validity window and clock synchronization.
- Appropriate key usage / EKU.
- Protocol/cipher/algorithm compliance.
- System-appropriate revocation semantics.
- Clients/servers never ignoring validation failures.
- Application-layer authorization post-handshake.

### 8.4. Tool-Based Verification

In authorized environments, TLS client/server tools inspect handshakes, chains, hostnames, and protocols. For instance, OpenSSL can inspect an endpoint's presented certificates:

~~~bash
openssl s_client -connect api.internal.example:443 -servername api.internal.example -showcerts
~~~

This illustrative command opens a TLS connection and prints the certificate chain; it does not prove valid application authorization. For mTLS checks, load client certs/keys from protected keystores and keep private keys out of shell history or logs. Never copy production keys to a terminal just to run tests.

## 9. Certificate Renewal, Rotation, and Transition

Certificates expire; waiting until right before expiry risks outages. **Renewal** issues a new certificate for the same identity/profile. **Rotation** may change the keypair, certificate, or both. **Rollover** typically describes shifting trust/keys/issuers across versions or CAs. Keep semantics distinct in state machines.

### 9.1. Renewal Schedules Based on Expiry and Recovery Time

No single threshold fits every certificate. Factor in:

- Issuer TTL and policies.
- CA/provider issuance latency.
- Rollout duration across all replicas/regions.
- Deploy/restart frequency and hot-reload support.
- Consumer/peer caching and trust propagation.
- Maintenance windows, batch schedules, and criticality.
- Time needed to retry, recover, or switch issuers.

Short-lived certificates limit key-exposure windows yet increase dependence on automation and control plane availability. Long-lived certificates cut renewal frequency yet widen exposure. Choose TTLs from risk models, not habit.

### 9.2. Lifecycle State Machine

~~~mermaid
stateDiagram-v2
    [*] --> requested
    requested --> validated
    validated --> issued
    issued --> distributed
    distributed --> active
    active --> renewal_due
    renewal_due --> issuing_new
    issuing_new --> new_version_ready
    new_version_ready --> deploying
    deploying --> verifying
    verifying --> active_new: consumers verified
    verifying --> blocked: verification failed
    blocked --> deploying: remediation
    active_new --> retiring_old
    retiring_old --> retired
    active --> revocation_pending: compromise or policy
    revocation_pending --> revoked
    issued --> failed
    validated --> denied
~~~

This is an illustrative state model. Production systems may add `partially_deployed`, `unknown`, `reconciling`, `expired`, or `superseded`. Never jump to `active_new` merely because an issuer returned a certificate.

### 9.3. Safe Rotation with Overlap

Where backends, peers, and policies permit, transition via:

1. Generate new keypair/certificate.
2. Validate certificate profile, chain, SAN, and expiry.
3. Distribute to one canary/replica.
4. Reload/restart and verify handshake.
5. Roll out to remaining consumers/replicas.
6. Monitor TLS errors, auth, and SLOs.
7. Once all consumers migrate, retire/revoke the old certificate/key per policy.

Overlap is not always safe. If key compromise is suspected, incident response may require immediate revocation instead of waiting for overlap. If an issuer or peer supports only one certificate at a time, plan a matching migration path.

### 9.4. Certificate Renewal Does Not Always Rotate Keys

Some policies permit key reuse during renewal; others require fresh keypairs. Reusing keys reduces churn yet extends key lifespan. Key rotation changes the public key and demands a new private key, affecting pinning, trust caches, and consumers.

Decisions depend on:

- Key compromise or suspected exposure.
- Crypto policy and key age.
- Support for non-exportable key generation.
- Certificate pinning or public-key allowlists.
- Ability to distribute multiple versions concurrently.
- Compliance mandates and issuer workflows.

Never label every renewal a key rotation; inventory must track key fingerprints/versions so operators see what actually changed.

## 10. Revocation, Expiry, and Handling Key Compromise

**Revocation** removes trust from a certificate or credential before its natural expiration. It applies when private keys leak, wrong identities are issued, services retire, or policies demand invalidation.

### 10.1. Scenarios Warranting Revocation

- Private key exposed or suspected copied.
- Certificate holds wrong SAN/identity or was issued without authorization.
- Workload/service compromised or identity revoked.
- Key algorithm/profile no longer acceptable.
- Service decommissioned and certificate unneeded.
- Issuer/CA compromised and trust must shift.
- Certificate bound to a consumer lacking valid owner or purpose.

Not every routine expiry requires explicit revocation. Yet on key compromise, waiting for `NotAfter` lets attackers keep impersonating the service throughout its remaining lifetime.

### 10.2. CRL and OCSP

Two common revocation publication mechanisms:

| Mechanism | How It Works | Things to Consider |
| --- | --- | --- |
| **CRL (Certificate Revocation List)** | CA publishes list of revoked serial numbers | Clients must fetch/refresh CRLs; list size and update lag impact behavior |
| **OCSP (Online Certificate Status Protocol)** | Client queries responder for certificate status | Availability, latency, privacy, client behavior when responder fails |
| **OCSP stapling** | Server attaches signed OCSP response to avoid client queries | Must refresh responses and handle expiry/status |
| **Short-lived certificates** | Short TTL shrinks residual validity after incidents | Requires automated renewal, accurate clocks, high control plane availability |

Clients and runtimes do not check revocation uniformly. Some soft-fail when responders time out; others skip CRL/OCSP checks by default. Verify **actual semantics on every consumer** and test them.

### 10.3. Revoking a Certificate Does Not Delete the Private Key

Revocation updates trust state, while copies of the private key may linger in:

- Pod/VM filesystems or memory.
- Node-local caches and volumes.
- Backups/snapshots.
- Old images or artifacts.
- Keystores, HSM/KMS key versions.
- Developer workstations or out-of-band copies.

On key compromise, address both **trust state and key material**. Inside HSMs, disable key handles or block crypto operations; for exported keys, trace copies and replace keypairs.

### 10.4. Emergency Revocation and Operational Impact

A revoked mTLS client certificate causes new connections to fail. Already-established TLS sessions, however, can persist until closed or expired depending on system behavior. Session resumption, connection pooling, and caches also affect when revocation takes effect.

Runbooks must specify:

- Which issuer/CA/KMS executes revocation.
- How peers check status and with what propagation delay.
- Whether connection pools must close or workloads restart/roll out.
- How to confirm all replicas and regions stopped accepting the old certificate.
- Accountable owners and completion criteria.

## 11. CA Rollover and Trust Migration

Changing a CA or trust anchor carries a wider blast radius than renewing a leaf certificate. If clients trust only the old CA while servers switch to an undistributed new chain, handshakes fail. If clients accidentally trust an unintended CA, trust boundaries widen.

### 11.1. Overlap Rollover Procedure

When the old CA is uncompromised and overlap is feasible:

1. Create or prepare the new CA/intermediate per policy.
2. Distribute a trust bundle containing both old and new CAs to clients.
3. Verify clients received and trust the new chain.
4. Start issuing leaf certificates from the new issuer to a canary.
5. Verify server/client handshakes and mTLS authorization.
6. Gradually migrate services, regions, and consumers.
7. Verify inventory shows zero leaf certificates still depending on the old CA.
8. Remove the old CA from the trust bundle under a change plan.
9. Revoke/retire the old issuer and retain audits/metadata per retention.

### 11.2. If a CA or Intermediate Is Compromised

Do not blindly apply routine overlap rollovers. A compromised trust anchor or intermediate invalidates trust across every certificate beneath it. Incident response must assess:

- Which CA/key was affected and which chains depend on it.
- Which certificates were issued during the exposure window.
- Which client trust stores trust that CA.
- Re-issuance and keypair-replacement feasibility.
- How to distribute emergency trust updates.
- Impact on service-to-service traffic, external partners, and unmanaged devices.
- Audit evidence and notices required for owners/peers.

Immediate **CA distrust** may be necessary despite outage impact. That is an organization-level incident decision, not a single developer's self-service action.

### 11.3. Trust Bundle Versioning

A trust bundle should track:

- Bundle ID and version.
- Fingerprints of included CA certificates.
- Issuer/source and owner.
- Issuance time, validity, and status.
- Target consumer cohorts.
- Rollout/verification status.
- Change/incident reference and rollback plan.

Never track lifecycle solely via one static `ca-bundle.pem` filename. Track **which content version** consumers are actually using, not just file names.

## 12. Certificate and Key Inventory and Ownership

You cannot renew or revoke on time if the organization does not know which certificates exist, which services use them, and who owns them.

### 12.1. Minimum Inventory Fields

| Group | Required Metadata |
| --- | --- |
| Identity | Certificate ID, service ID, owner group, environment, SAN/profile |
| Issuance | Issuer, CA chain, serial number, `issued_at`, `not_before`, `not_after` |
| Key | Key reference/fingerprint, algorithm, size/curve, exportability |
| Purpose | `serverAuth`/`clientAuth`/signing or approved usage |
| Consumer | Workload/endpoint/replica/cluster or trust bundle cohort |
| Lifecycle | `requested`/`issued`/`active`/`renewal_due`/`revoked`/`retired` |
| Policy | Profile version, TTL, approval/change reference |
| Operations | Last renewal, last verification, failure state, correlation ID |

Never store private keys or credentials in inventory. Key references must never act as bearer tokens; key reads or crypto operation permissions remain enforced by KMS/HSM/secret stores.

### 12.2. Ownership Extends Beyond the Requester

Automation may request a certificate, while the service owner owns the endpoint, the platform/PKI team owns the issuer, SRE owns rollouts, and security/IAM defines policies. Inventory should distinguish:

- Business/service owner.
- Technical consumer owner.
- PKI/issuer operator.
- Runtime/rotation controller owner.
- Security policy owner.

Unowned certificates risk expiring unnoticed or getting revoked without knowing which consumers depend on them.

### 12.3. Discovering Unmanaged Certificates

Inventory can aggregate from:

- Catalog and self-service binding records.
- CA issuance records.
- Cloud certificate managers/KMS/HSM.
- Kubernetes Secrets, ingress/gateway configs, and service meshes.
- Authorized endpoint discovery/TLS scans.
- Repository/manifest metadata and CMDBs where helpful.

Endpoint scans detect only actively served certificates; they miss standby certs, out-of-runtime private keys, and infrequently used certs. Reconcile against issuer records and owners.

### 12.4. Orphan and Unmanaged Certificates

Flag states requiring review:

- Missing owner or deleted service.
- Active certificate with no valid consumer.
- SAN pointing to domains/hostnames no longer owned.
- Key reference lacking workload binding.
- Expired certificate still presented by an endpoint.
- Issuer no longer trusted by policy.
- Certificate running in production with no issuance record.

Do not let a batch job blindly auto-revoke every orphan before verifying dependencies and environments. Use `quarantined`/`needs_review` states, assign an owner, and set a remediation deadline.

## 13. Automating Lifecycle Through the IDP

An IDP should turn requesting, renewing, and checking certificates into self-service capabilities while keeping execution authority in proper issuers/controllers.

### 13.1. Components

| Component | Responsibility |
| --- | --- |
| Service catalog | Display owner, profile, expiry/status, consumer metadata per permissions |
| Templates | Register required identity, profile, and bindings upon service creation |
| Self-service API | Receive requests, authenticate callers, check policies |
| Identity provider | Verify users/workloads and trust domains |
| PKI issuer/CA | Sign and issue certificates per profile |
| Key agent/KMS/HSM | Generate, hold, or operate private keys |
| Runtime integration | Install certs/keys or provide key operations |
| Rotation controller | Monitor expiry, renewal, distribution, and verification |
| Policy engine | Decide SAN, profile, TTL, approvals, and scope |
| Observability | Log metadata, metrics, alerts, and audits without key material |

### 13.2. Metadata-Only API Contract

~~~yaml
request:
  service_id: orders-api
  environment: staging
  certificate_profile: internal-service-mtls
  workload_identity_ref: orders-api-staging
  requested_san:
    uri: spiffe://corp.example/ns/orders/sa/orders-api
  renewal_policy: automatic
response:
  request_id: cert-req-194
  certificate_ref: cert-orders-staging-v3
  key_ref: key-orders-staging-v3
  state: issued_pending_installation
  expires_at: "2026-12-02T10:00:00Z"
~~~

Illustrative example. The API returns references and statuses, never private keys. Public certificates can go to consumers, yet trust, SANs, and metadata still require authorized governance.

### 13.3. Checking Authorization at Every Boundary

- Developers may request profiles for services in their owner group.
- Control plane verifies workload identity or registration.
- Policy engine checks SAN, environment, purpose, and TTL.
- Issuer checks profile and signing authority for the request.
- Key service verifies principal/action/key reference for crypto operations.
- Runtime receives certs/keys only for the matching workload.
- Rotation controller processes only assigned certificates.

Never assume because the IDP checked permissions once that the issuer/KMS can skip its own authorization. Boundaries can be called directly or modified in transit.

### 13.4. Lifecycle Event Contract

Events should include:

- Certificate reference and version.
- Service/environment/profile.
- Principal/action and policy decision.
- Issuer/result/reason code.
- Expiry, `renewal_due`, and consumer verification state.
- Operation/correlation ID.

Never log private keys, CSRs with unneeded sensitive fields, issuer tokens, raw provider responses, or keystore passwords. If CSRs must be retained, enforce separate access/retention; usually public-key/fingerprint metadata suffices for traceability.

## 14. Monitoring Expiry, Renewal Windows, and SLOs

A certificate lifecycle service must trigger renewal early enough to recover if issuers, agents, or runtime integrations fail.

### 14.1. Metrics and Alerts

| Metric | Meaning |
| --- | --- |
| Certificates expiring by window | Count of certificates nearing expiry by cohort |
| Renewal success rate | Percentage of renewals completing per policy |
| Time to renewed-and-verified | Duration from `renewal_due` to consumer verification |
| Renewal backlog age | Time certificates spend awaiting processing |
| Distribution failures | Installation/reload/propagation errors |
| Handshake failures | TLS/mTLS errors by stage/reason |
| Revocation propagation time | Duration until peers reject revoked credentials |
| Unowned certificate count | Certificates lacking valid owners |
| Trust bundle rollout coverage | Percentage of consumers holding required bundle version |

Metric labels should use normalized profile, environment, issuer class, result, and reason code. Keep private keys, full SANs/secret paths, and individual certificate IDs out of labels to avoid cardinality explosions and topology leaks.

### 14.2. Time-Remaining Alert Tiers

Tier alerts as:

- Renewal due: controller should initiate processing.
- Renewal at risk: remaining time is tight relative to recovery time.
- Critical expiry: imminent risk to endpoints/consumers.
- Expired but still served: runtime presents an already-expired certificate.
- Issued but not installed: new certificate has not reached consumers.
- Trust rollout incomplete: clients lack the new CA bundle.

Base thresholds on TTL, issuer SLA, consumer count, and rollout capability; never apply one fixed day count across all certificates.

### 14.3. Definition of Done

A certificate is **renewed and usable** when:

1. New certificate matches profile, SAN, issuer, validity, and key.
2. Key/reference is installed or usable on the right workload.
3. All in-scope consumers/replicas received the version.
4. TLS/mTLS handshakes and application authorization pass.
5. Old certificate is retained or revoked per policy.
6. Inventory/catalog and audits reflect real state.

An issuer returning `issued` is only an intermediate step. Never report issuance success rate as lifecycle completion rate.

## 15. Kubernetes, Service Meshes, and Runtime Certificate Delivery

Kubernetes is a popular IDP environment, yet cluster certificate management spans many boundaries: API server, etcd, nodes, Pods, ServiceAccounts, CSI drivers, ingress controllers, and service meshes.

### 15.1. Integration Patterns

| Pattern | How It Works | What Needs Governance |
| --- | --- | --- |
| **Kubernetes Secret** | Cert/key stored as Secret and mounted/injected into Pod | RBAC, encryption at rest, backups, node access, rollouts |
| **cert-manager** | Controller manages Certificate resources and issuer integrations | RBAC/CRDs, issuer credentials, renewal, Secret targets, status |
| **Secrets Store CSI Driver** | Mounts external store secrets into Pod volumes | Node plugin, provider identity, volume perms, refresh |
| **Service mesh** | Mesh automatically issues workload certs and runs mTLS | Control plane identity, trust bundle, proxy/sidecar, policies |
| **SPIRE integration** | Agent issues SVIDs via workload attestation | Node/workload attestation, registrations, trust domain |
| **Ingress/gateway controller** | Consumes certificate to terminate TLS | Secret access, reloads, HA, endpoint verification |

Each pattern carries distinct threat models and semantics. Never assume every controller updates running processes or every app auto-reloads files.

### 15.2. Kubernetes Secrets Are Not Full Vaults

A Kubernetes Secret is an API object distributing sensitive data to workloads. Base64 encoding is not encryption. Evaluate:

- Encryption at rest for etcd and backups.
- Minimal RBAC; avoid namespace-wide `list/watch` on secrets unless necessary.
- Node, kubelet, exec/debug, and privileged Pod access.
- Namespace isolation and permissions to create Pods using ServiceAccounts.
- CSI / External Secret controller scope.
- Secret sync copies, snapshots, and retention.
- Process reload/restart when certs/keys change.

Someone lacking direct `get Secret` access can still launch a Pod/Deployment reading the secret if workload/ServiceAccount controls are weak. Evaluate **effective access paths**, not just the `get` verb.

### 15.3. cert-manager and Issuer Boundaries

`cert-manager` automates creating, renewing, and managing Certificate resources. However:

- Creators of Certificate objects must not freely pick any issuer or SAN.
- Broad `ClusterIssuer` objects need tight protection.
- Private keys in target Secrets need proper RBAC and mount permissions.
- Issuer credentials and webhook providers need narrow scopes.
- Status conditions must never expose raw private keys or provider secrets.
- Successful renewal must be verified at ingress/workloads/peers.

A template can scaffold valid Certificate resources while admission/policy checks still enforce namespace, `issuerRef`, DNS names, usages, and TTLs.

### 15.4. Service Mesh Identity

Service meshes issue short-lived certificates and automate mTLS, reducing app boilerplate while shifting trust onto the mesh control plane, agents, and proxies. Verify:

- Mesh CA and trust domain.
- How proxies authenticate workloads.
- Authorization policies by service identity.
- Trust bundle distribution/rotation.
- Sidecar/ambient data plane health.
- Behavior when control planes or certificate issuers fail.
- Which workloads bypass the mesh and why.

Mesh mTLS never replaces application-layer authorization when services enforce API-, tenant-, or resource-level rules.

### 15.5. Reloads and Connection Lifecycles

Updated certificate files do not guarantee processes loaded the new cert. Depending on runtime:

- Processes may read files only at startup.
- Sidecars may reload while upstream connection pools keep old sessions.
- Ingress controllers may need Secret updates plus worker reloads.
- TLS session resumption can preserve old state temporarily.
- Some apps cache trust bundles longer than expected.

Acceptance tests must verify the **certificate fingerprint/version served by the endpoint**, live handshakes from real clients, and state across all replicas.

## 16. Connection Identities to External Systems

IDPs manage both internal traffic and connections to partners, SaaS apps, payment providers, and managed databases. Each peer has different trust models and rotation mechanics.

### 16.1. Connection Types

| Connection Type | Suitable Identity | Lifecycle Governance |
| --- | --- | --- |
| Internal service-to-service | Workload identity, mTLS certificate | Internal issuer, short TTL, auto renewal |
| Public HTTPS client | Peer TLS server identity; separate token/API credential | Public CA trust, endpoint verification, token lifecycle |
| Partner mTLS | Client certificate and partner trust bundle | CSR/approval, partner onboarding, coordinated renewal/revoke |
| Database TLS | DB server cert; client identity per architecture | Trust store, hostname verification, separate DB auth |
| Cloud API | Workload federation or cloud identity | IAM trust policy, token TTL, audience |
| Legacy appliance | File keystore cert/key or static account | Inventory, controlled rollout, migration plan |

Never use one client certificate to replace all API tokens/passwords. TLS certificates prove connection-layer identity; business APIs may still require separate authorization or credentials.

### 16.2. Partner mTLS Onboarding

A standard journey includes:

1. Register partner and technical owner.
2. Exchange trust requirements, CA chains, SAN formats, key algorithms, and TTLs.
3. Verify partner identity and domain/account ownership.
4. Issue client certificate per profile and approval.
5. Install trust bundles/certificates on matching endpoints.
6. Verify handshakes, authorization, and test traffic.
7. Set up expiry alerts, renewal contacts, and incident channels.
8. Rehearse revoke/rotate before production launch.

Partner onboarding must name contacts accountable when certificates near expiry or keys are compromised—never wait until expiration day to hunt for an external contact.

### 16.3. Certificate Pinning and Trust Migration

Some clients pin public keys or certificate fingerprints. Pinning tightens verification yet complicates rotation and CA rollovers unless pin updates exist. Ensure:

- Distinguish pinning leaf certificates, public keys, or CAs.
- Stage overlap/new pin sets before swapping keys.
- Test both old and new app versions.
- Account for client update cadences and offline devices.
- Keep an incident path if an old pin must be dropped urgently.

Never deploy pinning without explicit update and recovery procedures; otherwise routine rotations turn into prolonged outages.

### 16.4. Clocks and Timekeeping

Certificate validity relies on timestamps. Clock drift makes valid certificates look expired or not yet valid. Ensure:

- Reliable time synchronization on nodes, VMs, container hosts, and control planes.
- Clock-skew monitoring.
- Sufficient renewal buffers.
- Proper time handling in tests and DR.
- Never alter system clocks casually to bypass certificate errors.

## 17. PKI Availability, Disaster Recovery, and Outages

PKI is a critical dependency. If issuers/CAs, KMS/HSMs, identity providers, or trust bundle services go down, workloads may fail to fetch new certs or verify peers.

### 17.1. Classifying Dependencies

- **Issuance dependency:** needed to mint new certificates.
- **Renewal dependency:** needed to sustain short-lived workload identities.
- **Handshake dependency:** clients normally verify chains locally, yet may depend on OCSP/CRL or network.
- **Key-use dependency:** workloads hit KMS/HSM on every sign/decrypt.
- **Trust distribution dependency:** clients receive CA bundles and policies.
- **Control-plane dependency:** IDP updates bindings/catalog/owners.

Not every PKI outage drops existing TLS connections instantly. Impact depends on caches, TTLs, new handshakes, revocation modes, and key usage patterns.

### 17.2. Designing Availability

| Layer | Measures |
| --- | --- |
| CA/issuer | Appropriate HA, backup/recovery, permission controls |
| KMS/HSM | Multi-zone/region per key semantics, quotas, tested failover |
| Identity provider | Availability, token TTLs, designed federation fallbacks |
| Trust bundles | Versioned distribution, valid caching, rollout status |
| Rotation controller | Durable queues, idempotency, reconciliation, retries |
| Runtime | Graceful error handling, reload/reconnect, health checks |
| Observability | Alerts on expiry backlogs, issuer errors, handshake failures |

Never replicate root CA private keys casually for HA without proper HSM/ceremony and dual control. Never trade availability for key exposure.

### 17.3. Behavior During Temporary Issuer Outages

- Never self-generate private keys/certificates from an untrusted CA.
- Never disable hostname verification or mTLS for a "quick fix."
- Never rely on expired certificates as an unbounded fallback.
- Use retry/backoff and `reconciling` status.
- Track remaining time before expiry.
- Prioritize renewals by workload criticality and remaining lifetime.
- Trigger tested DR/failover when criteria are met.
- Notify owners of impact and remaining windows—never send private keys.

### 17.4. Disaster Recovery and Key Backups

Backing up CA/KMS/HSM keys carries high risk. Define:

- Which keys are backed up vs. non-exportable.
- Who may perform backups/restores.
- Quorum/dual control and custody rules.
- Protection of backup encryption keys.
- Backup locations, regions, and access controls.
- Restore procedures and audit trails.
- Periodic restore testing in isolated environments.

Do not back up every leaf private key "just in case." Where workloads can regenerate identities/keypairs, re-issuing is often safer and easier to govern than restoring old keys.

### 17.5. RTO/RPO and Certificate Lifecycles

Define PKI/identity RTO/RPO by impact:

- If the issuer stops for 30 minutes, which certificates expire?
- Can existing workloads stay running without issuing new credentials?
- Which requests fail during a KMS outage?
- If a CA is compromised, how fast can trust updates reach all clients?
- If inventory is lost, from which authoritative sources can the cert-owner-consumer map be rebuilt?

Do not set one blanket RTO for all of PKI without separating issuance, trust distribution, and crypto operation dependencies.

## 18. Incident Response: Key Compromise, Mis-Issuance, and Trust Failures

Certificate/identity incidents risk impersonation, dropped connections, or signing abuse. Runbooks must distinguish **private key compromise, certificate mis-issuance, CA compromise, trust bundle errors, and identity impersonation**.

### 18.1. Key Compromise

1. Identify key reference/fingerprint, owner, purpose, certificates, and affected consumers.
2. Assess attacker access to the key, crypto operation rights, and copies.
3. Block or disable key operations if needed and authorized.
4. Revoke certificates/identities per CA/peer semantics.
5. Generate fresh keypairs from trusted sources and issue new certificates.
6. Install across consumers; verify handshakes and authorization.
7. Handle old keys in files, volumes, backups, images, caches, and HSM/KMS.
8. Inspect audits/usage for suspicious operations.
9. Update inventory, policies, and tests to prevent recurrence.

### 18.2. Certificate Issued with Wrong SAN or Identity

- Block certificate usage and identify endpoints/peers that trusted it.
- Revoke the bad certificate.
- Audit CSR source, ownership checks, issuer profile, and approvals.
- Check whether other certificates were issued under the same flaw.
- Reissue with accurate SAN/profile and verify handshakes.
- Fix policies/admission/registration to block similar requests.

### 18.3. Corrupted Trust Bundle

A trust bundle missing a CA breaks handshakes; one adding an unintended CA lets clients trust unexpected peers. Respond by:

- Identifying bundle version and affected consumer cohort.
- Halting rollout if not yet widespread.
- Rolling back or shipping a corrected bundle per procedure.
- Checking which content clients/replicas loaded.
- Verifying handshakes and authorization post-recovery.
- Recording fingerprints and policy versions.

### 18.4. Impersonated Workload Identity

If an attacker obtains a workload's SVID/certificate or token, they can impersonate the service. You must:

- Revoke affected registration/identity bindings.
- Disable or constrain the workload principal.
- Reissue identity strictly to a clean workload.
- Audit node/agent/ServiceAccount permissions and attestation sources.
- Inspect service access logs and executed actions.
- Ensure target services never rely solely on identity names while skipping authorization.

### 18.5. Metadata-Only Incident Records

Incident records should preserve:

- Incident ID, severity, `detected_at`, and owner.
- Scoped certificate/key reference and fingerprint.
- Service, environment, issuer, and trust domain.
- Actions executed, policy/approvals, and timestamps.
- Consumer verification and revocation states.
- Known impact, unresolved copies, and next review.

Never store private keys, issuer tokens, or raw CSRs/requests without an evaluated requirement.

## 19. Testing Certificate and Key Lifecycles

Tests must go beyond verifying an issuer returns a certificate. Test identity, trust, runtime installation, handshakes, renewals, and revocations.

### 19.1. Test Matrix

| Category | Test | Expected Outcome |
| --- | --- | --- |
| Issuance | Valid principal requests valid profile | Issues right SAN/usage/TTL |
| Ownership | Requester asks for out-of-scope SAN | Denied |
| CSR | Valid CSR signature with unowned SAN | Denied |
| Keys | Workload lacks read/export key rights | Denied |
| KMS/HSM | Principal calls unauthorized operation | Denied and audited |
| Trust | Client does not trust CA chain | Handshake fails |
| Hostname | SAN mismatches endpoint | Client rejects |
| EKU | Client cert used for wrong purpose | Rejected per policy |
| Expiry | Expired certificate | Rejected |
| Renewal | New cert issued and installed | New fingerprint served by all consumers |
| Rotation | One replica not reloaded | Not marked `completed` |
| Revocation | Revoked certificate | Consumers enforce per defined semantics |
| CA rollover | New bundle rolled out by cohort | Clients trust new chain before leaf switch |
| Outage | Issuer timeout | Retry/reconcile; no duplicates or untrusted fallback |
| Inventory | Unowned certificate | Alert/review; never blindly deleted |

### 19.2. Critical Negative Tests

- Staging workload cannot obtain a production certificate profile.
- Developers cannot request SANs belonging to other services.
- Pipelines cannot export private keys or call signing keys outside release scope.
- Certificate issuers refuse to sign CA certificates when profiles allow leaves only.
- Clients cannot disable hostname verification on golden paths.
- Rotation controllers cannot retire certificates actively used by consumers outside plans.
- Knowing a certificate ID does not grant viewing key references/secrets.
- Revoked certificates never show as `active` due to stale catalog caches.

### 19.3. Using Test Fixtures and Test Keys

Never use production private keys or live authoritative certificates in tests. Use:

- Dedicated test CAs/trust domains.
- Test keypairs and fixture certs untrusted in production.
- Hostnames in test domains.
- Test workload identities and sandbox policies.
- Dummy markers for secret/key references.
- Issuer/provider simulators to test timeouts, invalid SANs, and revocations.

Test data must never accidentally enter production trust stores or share boundaries with real workloads.

### 19.4. Verifying Actual Consumers

When verifying certificate versions:

- Read certificate metadata/fingerprints actually presented by endpoints.
- Verify SAN, issuer, validity, and EKU.
- Run test handshakes from environment-matched clients/peers.
- Check every replica, region, and ingress node.
- Verify application authorization post-handshake.
- Confirm old certificates are no longer served per policy.

Never treat issuer notifications as sole proof. **The issuer knows what it issued; runtime verification proves what the application uses.**

## 20. Common Mistakes in Lifecycle Management

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating certificates as private keys | Leaks keys or misclassifies bundles | Inventory certificates, key refs, and exportability separately |
| Treating requester-supplied SANs as verified identity | Issuer mints certs for other services/domains | Verify ownership and identity attestation |
| Signing any CSR with a valid signature | CSR may claim out-of-scope SANs | Validate principal, profile, SAN, and approval |
| Sharing one CA/profile across environments without boundaries | Staging identities trusted in production | Separate trust domains/profiles or enforce strict policies |
| Issuing broad wildcard SANs | Single key impersonates too many endpoints | Scope SANs by service/purpose |
| Letting leaf certificates live too long | Extends key-compromise exploitation windows | Appropriate TTLs and automated renewal |
| Short-lived certs without renewal automation | Frequent expiry outages | Monitor renewal backlogs and consumer checks |
| Rotating certificates while keeping old keys | Key compromise remains unresolved | Distinguish renewal from key rotation; swap keys as needed |
| Copying private keys to Git/CI/images for easy deploy | Keys spread across systems | Runtime keystores, KMS/HSM, or secret delivery |
| Skipping auth on non-exportable KMS keys | Principals abuse sign/decrypt operations | Constrain crypto operations, context, and audits |
| Sharing one private key across services | Wide blast radius, hard per-service revoke | Dedicated keys/certs per workload and purpose |
| Treating mTLS as complete authorization | Authenticated peer calls unauthorized APIs | Enforce application/service-layer authorization |
| Disabling hostname checks to work around errors | Clients trust wrong servers | Fix SAN/chain/trust; never skip verification |
| Assuming "certificate issued" means service updated | Processes keep serving old certificates | Check fingerprints/handshakes across all replicas |
| Treating Kubernetes Secret deletion as key revocation | Keys linger in Pods, backups, nodes/caches | Revoke at issuer/KMS and check copies |
| Leaving service account / Pod creation unchecked | Other workloads adopt privileged identities | Admission/RBAC and effective access-path reviews |
| Adding new CAs without verifying consumers | Broadens trust or breaks handshakes | Versioned trust bundles, cohort rollouts |
| Removing old CAs before clients load new ones | Widespread outages | Safe overlap; verify before retiring |
| Using OCSP/CRL without testing client semantics | Some clients soft-fail or ignore checks | Test runtime behavior and decide fail-open/closed |
| Revoking certs without closing old sessions | Existing connections persist | Handle connection pools, session resumption, restarts |
| Skipping time synchronization | Valid certs rejected as expired/not-yet-valid | Time sync and clock-skew monitoring |
| Auto-backing up all private keys | Creates extra sensitive copies | Back up by key class and recovery policy |
| Treating endpoint scans as complete inventory | Misses standby keys and unused certs | Reconcile CA records, catalog, and owners |
| Auto-deleting orphan certificates | Breaks undiscovered dependencies | Quarantine/review and trace consumers |
| Tracking one SLO for issuance alone | Misses rollout/handshake/revocation | Measure renewed-and-verified and trust propagation |

## 21. Integrating Lifecycle into the Service Catalog and Golden Paths

Certificate lifecycles belong inside developer workflows for creating and operating services, not in a forgotten separate portal visited only during expiry alerts.

### 21.1. Metadata Displayed in the Catalog

A catalog entry can present:

- Service owner and technical owner.
- Certificate profile and purpose.
- Scoped certificate reference/truncated fingerprint.
- Issuer/trust domain.
- `NotAfter` and renewal status.
- Consumer/endpoint scope.
- Last verified handshake.
- Rotation/renewal operations and support contacts.

Never expose private keys, key exports, CA signing credentials, or raw provider responses. Internal SANs/hostnames also need appropriate scoping.

### 21.2. Proper Certificate Initialization in Templates

When scaffolding a new service, templates can:

1. Register workload identity.
2. Select an approved certificate profile.
3. Request scoped SANs/URIs.
4. Generate keys/CSRs inside agents or KMS/HSM.
5. Issue certificates from the issuer.
6. Wire certificate references into runtime integration.
7. Register renewal policies and owners.
8. Populate catalog metadata.

Templates must never ask developers to generate private keys on laptops and upload them to Git or paste them into portals.

### 21.3. Self-Service Renewal

A developer/service owner should be able to:

- View certificates approaching expiry.
- Check whether renewal started or is blocked.
- Trigger renewal if allowed by profile.
- View consumer verification state.
- See if endpoint/partner trust updates are needed.
- Request support when policy or issuer disallows self-service.

Automation should handle routine renewals. Developers never need CA admin rights or private-key export rights for everyday operations.

### 21.4. Policy-as-Code and Guardrails

Policies can enforce:

- Permitted profiles per service type/environment.
- SANs within ownership scope.
- Valid key algorithms/usages.
- TTLs within bounds.
- Right issuer/trust domain.
- Approvals for special SANs/usages.
- No out-of-scope private keys or trust bundles.

Admission, API, and issuer policies must align. If only the UI checks SANs, callers bypass it via API. If only the API checks while the CA accepts unverified requests, the boundary remains bypassable.

## 22. Scenario A: Creating a New Service with Internal mTLS

### 22.1. Context

The orders team creates `orders-api` staging from a template. It must call `payments-api` staging over mTLS. The IDP provides a workload identity provider, internal PKI issuer, and service catalog.

### 22.2. Design Decisions

| Component | Decision |
| --- | --- |
| Workload identity | Dedicated identity for `orders-api` staging |
| Certificate profile | Client mTLS, URI SAN in staging trust domain |
| Key generation | Workload agent generates key/CSR inside runtime boundary |
| Issuer | Non-production intermediate CA |
| Key storage | Protected agent/keystore, never saved in repo |
| Trust | `payments-api` trusts only the matching staging trust bundle |
| Authorization | Payments policy allows `orders-api` identity only on permitted APIs |
| Renewal | Controller auto-renews before expiry and verifies handshakes |
| Catalog | Alias, issuer, expiry, owner, state, and operation reference |

### 22.3. Journey

~~~mermaid
flowchart TD
    A[Developer creates orders-api staging] --> B[IDP verifies owner and workload]
    B --> C[Policy selects client mTLS profile]
    C --> D[Agent generates key and CSR]
    D --> E[Issuer validates SAN/profile and issues cert]
    E --> F[Agent installs key/cert into runtime]
    F --> G[orders-api calls payments-api]
    G --> H[payments-api checks trust, identity, and authorization]
    H --> I[Handshake and API tests pass]
    I --> J[Catalog records active status and expiry]
~~~

### 22.4. Completion Criteria

- Runtime identity verified, never inferred from self-declared service names.
- SAN matches `orders-api` staging workload.
- Keys absent from Git, images, CI logs, and catalog.
- `payments-api` enforces the right trust domain and authorization policy.
- Handshake passes from the real workload.
- Catalog marks `active` only after verification passes.
- Renewal automated with accountable owner.

If the issuer returns a certificate yet the workload has not reloaded, status must remain `issued_pending_installation` or equivalent—never `active`.

## 23. Scenario B: Renewing Production Certificates Across Replicas

### 23.1. Context

A production gateway runs six replicas whose TLS server certificate expires soon. The new certificate comes from the existing issuer; each replica reloads independently. External clients may cache sessions and trust state.

### 23.2. Pre-Renewal Planning

- Inspect inventory: SAN, issuer, key fingerprint, expiry, and all endpoints.
- Identify replicas, regions, load balancers, and ingress controllers.
- Verify the new certificate's chain, SAN, EKU, key algorithm, and TTL.
- Check whether two certificates can overlap.
- Choose canary, health checks, and halt triggers.
- Prepare rollback/forward-fix and on-call owners.
- Define when the old certificate can retire/revoke.

### 23.3. Cohort Execution

1. Issue new certificate/key version.
2. Install on one canary replica.
3. Verify the endpoint serves the new fingerprint and handshakes succeed.
4. Watch TLS errors, latency, and app health.
5. Roll out remaining replicas in cohorts.
6. Verify all regions/edge nodes.
7. Confirm traffic stopped using the old certificate per criteria.
8. Retire/revoke old certificate when safe and permitted by policy.

### 23.4. When One Replica Fails to Reload

Do not mark rotation `completed`. Determine:

- Which file/Secret version the replica uses.
- Whether the process supports reload.
- Whether proxies/ingress cache certificates.
- Whether node/CSI/agent distribution failed.
- Whether a safe restart/rollout works.
- Whether the replica can be drained from traffic while fixing.

The catalog must show `partial rollout` / `verification pending` so owners and SREs see reality accurately.

## 24. Scenario C: Partner mTLS Requiring CA Rollover

### 24.1. Context

A partner is replacing its intermediate CA. `orders-api` uses a client certificate to call the partner endpoint; the partner verifies the client cert too. Both sides must transition trust without disrupting transactions.

### 24.2. Dependencies to Record

- Current partner trust bundle and new version.
- New CA chain and when trust takes effect.
- Current client certificate, issuer, and expiry.
- Any client pinning or public-key allowlists.
- Partner/client rollout schedules and test windows.
- Security/operations contacts on both sides.
- Emergency revocation steps if the old CA is compromised.

### 24.3. Transition Plan

1. Obtain new fingerprints/chains through an independently verified channel.
2. Validate certificate chains and policies with the partner.
3. Add the new CA to the client trust bundle under a change plan.
4. Verify clients loaded the new trust bundle.
5. Test handshakes against endpoints using the new chain.
6. Coordinate gradual certificate/issuer cutover with the partner.
7. Monitor live transactions and handshake errors.
8. Remove the old CA once all consumers migrate and dependencies vanish.

If the old CA is compromised, skip routine overlap; incident owners must decide emergency distrust and cutover.

## 25. Workshop: Designing a Certificate Lifecycle for an IDP

### 25.1. Context

An organization has three needs:

**A. `orders-api` staging:** new service calling `payments-api` via mTLS, scaffolded from a software template.

**B. `public-gateway` production:** gateway with a TLS server certificate, six replicas, needing automated renewal.

**C. `partner-connector` production:** mTLS connection to a partner using a certificate from a CA scheduled for rollover.

The platform has a service catalog, self-service API, workload identity provider, PKI issuer, and secret manager. Operations currently lacks unified inventory and usually discovers expired certs only during outages.

### 25.2. Task A — Build Inventory

For each workload, specify:

- Service/technical owner and environment.
- Certificate purpose/profile, SAN, issuer, and trust domain.
- Key reference, algorithm, exportability, and storage.
- Consumers/replicas/peers and trust bundle version.
- `issued_at`, `not_after`, renewal window, and status.
- Renewal/revoke controller and incident owner.

Exclude private keys from inventory.

### 25.3. Task B — Design the State Machine

Diagram transitions from `requested` through `active`, `renewal_due`, `issuing_new`, `deploying`, `verifying`, `retiring_old`, `revoked`, and `retired`. Add `partial`/`unknown`/`reconciling` states where appropriate. Specify which events trigger each transition and which principals are authorized.

### 25.4. Task C — Write Policy Profiles

Create profiles for:

- `orders-api` staging mTLS client.
- `public-gateway` production TLS server.
- Partner mTLS production client.

Each profile must specify issuer, SAN scope, algorithm/key usage, TTL, approval, key storage, renewal, and revocation. Use synthetic domains/trust domains.

### 25.5. Task D — Testing

Design at least eight tests:

1. Valid requester receives matching certificate profile.
2. Requester asking for out-of-scope SAN is denied.
3. Staging workload cannot obtain production certificate.
4. Client rejects certificate with mismatched hostname.
5. Workload cannot export keys when policy mandates non-exportable.
6. Rotation stays incomplete while one replica holds the old cert.
7. CA rollover retires the old CA only after consumer verification passes.
8. Revoked certificates are rejected per defined semantics.

Add tests for issuer outages, clock skew, KMS quotas, and incomplete trust bundle rollouts.

### 25.6. Decision Record Example

~~~yaml
# Workshop template, not a production PKI config.
decision_id: orders-api-staging-mtls
service:
  id: orders-api
  environment: staging
  owner: orders-team
identity:
  trust_domain: spiffe://corp.example
  workload_ref: orders-api-staging
certificate:
  profile: internal-service-mtls
  issuer: nonproduction-intermediate
  san_scope: orders-namespace-only
  key_algorithm: ECDSA-P256
  key_exportable: false
  renewal: automatic
  rotation_verification: runtime_handshake
trust:
  peer: payments-api-staging
  bundle_version: staging-trust-v4
guardrails:
  - "No private key in Git, image, CI output or catalog"
  - "SAN ownership is verified"
  - "Cross-environment issuance is denied"
  - "Active state requires consumer handshake verification"
status: proposed_for_pilot
~~~

### 25.7. Self-Check Questions

1. How do certificates and private keys differ?
2. Why does a valid CSR signature not prove the requester owns the SAN?
3. What roles do trust anchors and intermediate CAs serve?
4. Why do trust bundles require versioning and rollout verification?
5. How does a non-exportable KMS/HSM key still require authorization?
6. How does TLS authentication differ from application authorization?
7. Why does "certificate issued" not mean runtime uses the new certificate?
8. How do renewal, key rotation, and CA rollover differ?
9. What operational limits apply to CRL and OCSP?
10. Does revoking a certificate automatically close existing connections?
11. When is overlap safe and when is emergency revocation required?
12. Why do short-lived certificates demand a reliable control plane?
13. How does inventory uncover orphan certificates?
14. What trust boundaries exist in Kubernetes Secrets, CSI, and service meshes?
15. If a CA is compromised, why should you not simply apply a routine rollover?

## 26. Acceptance Checklist for Managing Certificates, Keys, and Connection Identities

### 26.1. Inventory and Ownership

- [ ] Inventory tracks certificates, key references, issuers, SANs, purposes, owners, and consumers.
- [ ] Certificates and private keys are classified separately; key-bearing bundles are properly recognized.
- [ ] Every production certificate has both a service owner and a technical consumer owner.
- [ ] Reconciliation bridges catalog, CA issuance records, KMS/HSM, runtime, and endpoint scans.
- [ ] Workflows exist for orphan/unmanaged/expired certificates.
- [ ] Trust bundles track versions, fingerprints, owners, and rollout states.

### 26.2. PKI, Profiles, and Key Protection

- [ ] Root/intermediate/issuer hierarchy defines clear trust boundaries and owners.
- [ ] Certificate profiles constrain SAN, key usage/EKU, algorithm, and TTL.
- [ ] CSRs are verified for principal, ownership, and profile before signing.
- [ ] Private keys are generated via trusted random number generators.
- [ ] Key storage matches workloads and exportability policies.
- [ ] KMS/HSM operation permissions are scoped by principal/action/key/purpose.
- [ ] CA private signing keys have proper protection, dual control, and recovery policies.
- [ ] Zero private keys appear in Git, images, artifacts, CI outputs, logs, or the catalog.

### 26.3. Identity, TLS, and Runtime

- [ ] Workload identities are authenticated, never trusted from self-asserted service names.
- [ ] Trust domains and issuers isolate environments/purposes where required.
- [ ] Clients verify chains, SANs/hostnames, validity, EKUs, and trust.
- [ ] Hostname verification and validation checks are never disabled in TLS/mTLS as a quick fix.
- [ ] Application-layer authorization runs after TLS authentication.
- [ ] Kubernetes/CSI/service mesh/controller RBAC and effective access paths are verified.
- [ ] Runtime supports reload/restart/reconnect and certificate version verification.
- [ ] Trust bundles are distributed and verified across all in-scope consumers.

### 26.4. Renewal, Rotation, Revocation, and Resilience

- [ ] Renewal windows account for TTL, issuer latency, rollout, and recovery times.
- [ ] Rotation state machine separates `issued`, `distributed`, `active`, `verified`, and `retired`.
- [ ] Routine rotations use canary/overlap when safe plus rollback/forward-fix plans.
- [ ] Key compromise triggers an incident path and emergency revocation.
- [ ] CRL/OCSP/short-lived certificate semantics are tested against real clients.
- [ ] CA rollovers enforce trust bundle rollout, consumer verification, and retirement plans.
- [ ] KMS/HSM/issuer/identity outages have HA/DR, retries, and reconciliation.
- [ ] Key backups/recovery obey policy; private keys are never casually copied.
- [ ] Alerts watch expiry backlogs, renewal failures, handshake errors, and incomplete trust rollouts.

### 26.5. Testing and Developer Experience

- [ ] Positive and negative tests verify issuance, SAN ownership, trust, TLS/mTLS, and authorization.
- [ ] Tests cover certificate expiry, key rotation, revocation, and CA rollovers.
- [ ] Tests verify all replicas/endpoints serve the new certificate version.
- [ ] Tests use dedicated test CAs/keys/identities, never production private keys.
- [ ] Catalog shows owners, profiles, expiry, and state per permissions.
- [ ] Developers can request/renew and track status without CA admin rights or exporting private keys.
- [ ] Completion relies on runtime handshake/consumer verification, not merely issuer responses.
- [ ] Runbooks, owners, support paths, and partner incident communication protocols exist.

## 27. Applied Conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, certificates, private keys, and connection identities must be governed as **owned, consumer-tracked lifecycles**, not files generated once and forgotten. The service catalog holds metadata and status; templates/self-service APIs capture intent; policies validate requesters, SANs, purposes, and environments; PKI issuers mint certificates; KMS/HSM or runtime agents protect keys; workloads establish connections with verified identities; and rotation controllers renew and verify consumers.

A sound design separates **certificate issuance, key generation/use, TLS trust, application authorization, renewal, rotation, revocation, and CA rollover**. It verifies live endpoints serve the right certificates, every replica transitioned, and peers still validate chains cleanly. When a key or CA is compromised, the organization can revoke identities, rotate keys/trust, recover consumers, and preserve audits without leaking private keys.

This transforms PKI management from manual, expiry-prone toil into a self-service capability with guardrails, observability, and operational rigor inside the IDP.
