# Certificate Management

In the **Encryption and Keys** chapter, **certificate management** is the governance of the entire lifecycle of digital certificates and related components: **establishing the identity to be certified, selecting the issuer, generating and protecting keys, requesting issuance, deploying, verifying trust chains, monitoring, renewing, rotating keys, revoking, and retiring**. The goal is to ensure a system trusts **the right public key bound to the right identity within the right scope**, per policy and at the assessed time.

An online learning platform uses HTTPS on a public domain, mTLS between its API and report worker, an internal CA's certificates for admin services, and code/artifact signing certificates for release pipelines. Each type carries **different purposes, trust sources, usage conditions, lifespans, and risks**. If a system checks only a CA console showing "Issued" and declares all connections secure, it can miss an expired certificate actually loaded on an old pod, a chain missing an intermediate, an un-updated trust store, or an unauthorized copy of a private key.

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module: building evidence-based assessments proving a system meets security objectives—from risk analysis, requirements, and security controls through testing, auditing, finding remediation, and organizing continuous security assurance across development and operations. Thus, rather than merely learning certificate creation commands, we connect **risk → certificate requirements → controls → tests/evidence → assessment → finding/remediation → residual risk**.

**Key point:** Digital certificates do not create security by themselves. They support authentication and trust establishment **if** private keys are protected, identities are properly vetted, clients validate certificates accurately, certificates serve their intended purpose, and lifecycles are continuously operated and verified.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain certificates, public/private keys, CSRs, CAs, PKI, trust anchors, and certificate chains.
2. Read critical X.509 fields: subject, issuer, SAN, validity, serial number, key usage, extended key usage, basic constraints, and fingerprint.
3. Distinguish TLS server, client/mTLS, workload, CA, code signing, and other certificate use cases.
4. Analyze risks from expired certificates, misconfigured validation, wrong CAs/trust stores, leaked private keys, or mis-issued identities.
5. Establish workflows for inventory, issuance, deployment, renewal, rotation, revocation, retirement, and incident handling.
6. Define clear ownership across service owners, PKI/CA teams, platform, application, security assurance, and risk owners.
7. Design tests for **chain validation, identity matching, certificate purpose, key continuity/rotation, revocation behavior, and fail closed** in Java and distributed services.
8. Build evidence catalogs and **Claim–Argument–Evidence (CAE)**; distinguish design, implementation, and operating effectiveness.
9. Organize monitoring for certificate expiry, trust changes, anomalous issuance, and automation health.
10. Identify findings, evidence gaps, exceptions, and make residual risk decisions within authority.

## 2. What Is a Digital Certificate Actually?

### 2.1. Core Concepts

In many systems, an **X.509** certificate contains:

- The subject's **public key**;
- **Identity and attributes** described by the certificate;
- **Issuing organization** and identifying parameters;
- **Validity period**;
- **Restrictions/intended uses** of the key or certificate;
- **Digital signature** of the issuer over the certificate contents.

In plain terms, a certificate says: "the issuer confirms this public key is bound to the stated identity/attributes under the defined conditions."

**Certificates are generally public data; the corresponding private key is the secret that must be protected.** Never store, attach to tickets, or send private keys to others simply because you hold a valid certificate file.

### 2.2. Certificate, Key Pair, CSR, and Private Key

| Component | Role | Protection / Operations |
|---|---|---|
| **Private key** | Signs or performs corresponding cryptographic operations, proving key control | Access must be restricted; prioritize key management suited to risk |
| **Public key** | Key used by parties to verify signatures/operations per algorithm | Can be published; must bind to the right identity via trust |
| **Certificate** | Binds a public key to a subject and conditions, signed by an issuer | Must verify chain, name, purpose, validity, and policy |
| **CSR — Certificate Signing Request** | Certificate issuance request carrying the public key and requested details, typically with proof of possession | Normally contains no private key; requested content still needs validation |
| **CA — Certificate Authority** | Entity issuing and signing certificates per policy | CA signing keys are critical security assets |
| **Trust anchor** | Starting point trusted by a client per configuration/policy | Additions/removals, versioning, and distribution must be tightly governed |
| **Chain** | Sequence from leaf through intermediate CAs up to a trust anchor | Must verify constraints, not merely inspect issuer names |

**An identity inside a certificate does not equal authorization.** A service holding a valid certificate named "report-worker" does not automatically hold rights to export all student grades.

### 2.3. How Certificates Differ from Passwords and Bearer Tokens

A certificate provides evidence of a **public key** and identity within a trust scope. During TLS/mTLS, peers must verify the chain and prove possession of the corresponding private key via the handshake. This differs from a bearer token: anyone holding a valid token can use it under conditions accepted by the system.

However, if a **private key is copied**, another party can impersonate the subject under applicable usage conditions. Therefore, "certificates are public data" **does not mean keystore files containing private keys can be shared**.

## 3. PKI and the Chain of Trust

### 3.1. Typical Components

**Public Key Infrastructure (PKI)** encompasses technologies, processes, and roles to issue, manage, verify, and revoke certificates as well as govern trust.

An illustrative structure:

~~~mermaid
flowchart TD
    P["Policy, identity vetting, roles"] --> RA["Registration / approval process"]
    RA --> ICA["Issuing CA / intermediate CA"]
    ROOT["Root CA / trust anchor"] --> ICA
    ICA --> LEAF["Server, client, workload certificates"]
    LEAF --> APP["TLS/mTLS applications"]
    TRUST["Trust-store governance"] --> APP
    REV["Revocation/status services"] --> APP
    INV["Certificate inventory and monitoring"] --> LEAF
    INV --> A["Evidence / assurance assessment"]
    APP --> A
~~~

In practice, a **root CA** may stay offline and sign issuing/intermediate CAs. Some environments use public CAs, private CAs, managed certificate services, or mesh/workload identity models. Each model carries different responsibility boundaries; not every PKI has a separate RA unit.

### 3.2. Root CA, Intermediate CA, and Leaf

- **Root CA:** trust point distributed or configured in a trust store. A self-signed root certificate is not trusted simply because it is self-signed; clients trust it because it was **chosen as a trust anchor**.
- **Intermediate/issuing CA:** issues certificates within authority delegated by a root/higher CA, bound by constraints and policy.
- **Leaf/end-entity certificate:** certificate used by a server, client, or workload for a specific purpose, normally prohibited from signing certificates as a CA.

A verification path may look like:

~~~text
Trusted root (configured)
  └── Intermediate CA (valid signature/constraints)
         └── Leaf certificate (matching name and usage)
~~~

**Finding a matching issuer-subject chain does not automatically prove the chain is valid.** Clients must execute path validation per applicable rules: signatures, validity, basic constraints, key usage, name constraints/policies where present, algorithm strength, trust anchors, and revocation/status rules as configured on the client.

### 3.3. Trust Store and Keystore

- **Trust store:** set of CAs/trust anchors or objects trusted by policy to verify the peer's certificate.
- **Keystore:** repository holding key material or certificate entries used by a system; depending on format/tool, it may hold private keys plus chains or public certificates only.
- **Key management system/HSM:** system/mechanism managing and executing key operations; protection level, exportability, and auditing vary by type.

Do not assume a keystore is always "secure" or that a trust store holds only root CAs. Inspect **actual entries, read/write permissions, distribution methods, and runtime configurations**.

### 3.4. Root of Trust Is a Governance Decision

A root/CA installed in a trust store can impact **numerous communication sessions**. If an app adds an unvetted CA to its trust store "to stop TLS errors," it risks expanding the set of organizations/keys capable of certifying identities accepted by that app.

Adding/removing roots must therefore have **owners, justification, approvals, connection tests, and rollbacks**. Never treat root rollouts as mere config file edits.

## 4. Essential X.509 Structure

### 4.1. Common Fields

| Attribute | Purpose | Assurance Question |
|---|---|---|
| **Version** | X.509 structure version | Do clients/tools properly handle required extensions? |
| **Serial number** | Identifies certificate within issuer scope | Usable for tracking, revocation, and investigations? |
| **Issuer** | CA that issued the certificate | Does issuer belong to an approved chain? |
| **Subject** | Subject identity details | Validated according to policy? |
| **Subject Alternative Name (SAN)** | Additional names/identifiers like DNS or IP | Does actual endpoint name match the certificate? |
| **Not Before / Not After** | Validity window | Currently valid per accurate clocks and policy? |
| **Subject Public Key Info** | Algorithm and public key | Algorithm/strength compliant with baseline? |
| **Signature algorithm** | Issuer's signing algorithm | Accepted by clients and within current policy? |
| **Basic Constraints** | Distinguishes CA and subordinate signing capability | Prevented leaf from acting illegally as a CA? |
| **Key Usage** | Permitted cryptographic uses | Does key usage match the certificate? |
| **Extended Key Usage (EKU)** | High-level purpose like server/client auth per certificate | Is the certificate used for the right role? |
| **SKI/AKI** | Subject/issuer key identifier hints | Is chain building consistent? |
| **CRL Distribution Points/AIA** | Supplementary status/issuer sources where present | Do clients check or use them as designed? |
| **Certificate Policies / Name Constraints** | Additional conditions/policies when present | Does path validator enforce appropriate constraints? |
| **Fingerprint** | Hash digest identifying certificate bytes | Traces accurately to runtime certificates? |

Checking only subject and expiry **is insufficient** to certify a secure connection.

### 4.2. SAN and Hostname Verification

In modern HTTPS, **DNS names/IPs are expected inside SAN** per corresponding client/certificate rules. Never design apps that manually compare only Common Name (CN) while ignoring SAN. When a client hits a hostname, verify **the certificate is valid for the exact called hostname**, not just CA-signed.

For instance, a certificate holding a DNS SAN for a public API cannot automatically serve a different internal hostname or an IP literal without matching rules.

**SNI (Server Name Indication)** helps a server select a certificate when serving multiple names on one address; it does not replace client-side hostname verification.

### 4.3. Basic Constraints, KU, and EKU

A TLS leaf may be issued for **server authentication**, while an mTLS client certificate serves **client authentication**; CA certificates have distinct signing constraints. Determine **permitted uses** from X.509 fields, certificate type, issuance policy, and how TLS clients/servers enforce checks.

Never assume a certificate from a trusted CA is valid **for every purpose**. Nor may a certificate suited only for code signing serve as a TLS server certificate without validating constraints.

### 4.4. Using Certificate Fingerprints for Reconciliation

Fingerprints help identify certificate instances in inventories or investigations. Pick a policy-compliant hash strength, such as SHA-256 for identification; **fingerprints are not secrets** and do not prove trustworthiness without chain/identity validation.

When a certificate is **renewed with a new key or the same key**, its fingerprint changes if certificate bytes change; inventories must track **instances/versions**, not just subject names.

## 5. TLS Certificate Verification: What Do Clients Actually Check?

### 5.1. Conceptual Steps

A properly configured TLS client typically must:

1. Receive the server's certificate chain and **build a trust path** to an accepted trust anchor.
2. Verify signatures/constraints/validity and relevant path validation rules.
3. Verify the **endpoint name** matches an identifier in the certificate.
4. Confirm the certificate fits **TLS server usage** and algorithm policies.
5. Handle **revocation status** per actual client capabilities, requirements, and mechanisms.
6. Verify proof of possession/handshake, session algorithms, and fitting TLS policies.
7. Trust the channel only after peer authentication succeeds, while still enforcing **application authorization**.

This is a general model. Details vary across TLS versions, client libraries, and policies. Crucially, **never write a naive issuer comparison and call it path validation**.

### 5.2. Dangerous Anti-Patterns

- Skipping chain/hostname checks when self-signed certificates break test environments.
- Using trust-all verifiers in Java or HTTP clients even in production.
- Allowing a wrong-name certificate because it was "signed by the right CA."
- Accepting expired certificates to "keep the service alive" without risk evaluation/mitigations.
- Trusting all client-sent certificates without constraining CAs and identity mappings in mTLS.
- Embedding private keys inside images or repositories for manual deployment convenience.
- Skipping checks on actual **ingress/proxy/sidecar** certificates, looking only at provisioning files.

**Never solve TLS errors by disabling certificate validation.** Identify the root cause: name, chain, trust store, clock, network path, SNI, certificate purpose, or misconfiguration.

### 5.3. Valid Certificate Does Not Mean Authorized System

When an app calls an analytics vendor service, a valid TLS certificate only helps ensure the client talks to the matching endpoint identity within the trust model. It **does not prove** sending student data to that endpoint is authorized by the data owner, privacy policy, or contract. Transport encryption and authentication are **one control in the chain**.

## 6. Certificate Types and Applicability Boundaries

| Type | Used For | Notable Owner / Risk | Typical Evidence |
|---|---|---|---|
| **Public TLS server** | Authenticating public endpoints via HTTPS | Domain owner, ingress/platform; expiry and wrong SAN | Runtime certificates, chain/name tests, inventory |
| **Private/internal TLS server** | Authenticating internal endpoints | Private CA trust and service identity governance | Internal CA policy, runtime trust-store tests |
| **mTLS client certificate** | Proving client/workload identity in TLS | Workload owner, mapping, and revocation | Cert issuance, SAN/EKU, authz and negative tests |
| **Service-mesh workload identity** | Service identity in mesh when certificate-backed | Workload scope, control plane, sidecar, policy | Mesh config, actual peer auth, rotation logs |
| **Device certificate** | Identifying devices within system scope | Device onboarding, reissuance, loss/decommission | Device inventory, enrollment/revocation evidence |
| **Code signing certificate** | Signing artifacts/code per policy | Signer key custody, build provenance, verifier | Signed artifacts, verification, signer lifecycle |
| **Document/email signing certificate** | Signing documents or messages per purpose | Signer identity, keys, verification | Signature validation, certificate policy |
| **CA/intermediate certificate** | Issuing certificates within delegated authority | Key custody, constraints, audit, compromise impact | CA audits, profiles, key controls, trust reviews |
| **Test environment certificate** | Testing TLS and internal release flows | Separating production/test trust | Scope/configs, negative trust tests |

Because use cases differ, **a list of "expiring certificates" is not the entire assurance program**. Govern issuers, identities, key usage, trust, deployment, and revocation for each category.

## 7. Critical Risk Scenarios

| Risk ID | Scenario | Potential Consequence | Typically Needed Controls |
|---|---|---|---|
| CERT-R01 | Production endpoint certificate expires unrenewed | TLS outage, reduced availability | Inventory, expiry monitoring, automated renewal/reload |
| CERT-R02 | Server deploys certificate with wrong name/SAN | Clients fail endpoint verification or teams disable validation | SAN testing, deployment gates |
| CERT-R03 | Chain misses intermediate or uses uninstalled trust anchor | Some clients fail chain building, inconsistent outages | Chain tests across client population |
| CERT-R04 | Server/workload private key copied illicitly | Endpoint/subject impersonation within usage scope | Protected key custody, revoke/reissue, incident response |
| CERT-R05 | CA mis-issues certificate for another identity | Impersonation of affected target | Identity/domain control validation, issuance governance |
| CERT-R06 | Client disables hostname/chain verification | Accepts untrusted peers, heightened MITM risk | Safe TLS defaults, negative tests, code/config reviews |
| CERT-R07 | Trust store holds unapproved CA | Unintended expansion of certifying authorities | Trust anchor inventory, change approvals |
| CERT-R08 | Root/intermediate CA compromised or must rotate | Broad impact across trust/issuance chains | Protected CA keys, rollover/recovery planning |
| CERT-R09 | Renewed at CA yet pod/edge didn't reload | Runtime certificate expires despite green dashboard | Runtime probes, rollout/reload checks |
| CERT-R10 | Valid mTLS certificate mapped too broadly | Out-of-duty service calls sensitive APIs | Authorization policies, SAN/SPIFFE mapping tests |
| CERT-R11 | Certificate revoked yet peer skips check when policy requires | Spoofing/old authorization continues | Revocation design, actual client behavior tests |
| CERT-R12 | Certificate/key reused broadly across environments | Single key leak hits multiple services/tenants | Key isolation, issuance profiles, scoped keys |
| CERT-R13 | ACME/issuance automation compromised or overbroad DNS challenge rights | Unauthorized cert issuance, domain validation manipulation | Credential controls, DNS/IAM reviews, CT monitoring |
| CERT-R14 | Cert inventory misses legacy servers, sidecars, or vendor APIs | Undetected expiration or trust drift | Discovery + reconciliation |
| CERT-R15 | Signing certificate expires in artifact pipeline | Halts releases or breaks verification policies | Signer lifecycle, build/release tests |

Risk levels must be assessed by **asset, impact, likelihood, existing controls, scope, and evidence**, never assuming all expired certs carry identical severity. For example, a public endpoint failure can disrupt learning delivery; an mTLS client certificate failure can halt exports; a CA key compromise can impact entire chains across numerous services.

## 8. End-to-End Certificate Lifecycle

~~~mermaid
flowchart TD
    A["Identify need + identity + service owner"] --> B["Policy/CA profile + approval"]
    B --> C["Key generation + CSR/enrollment"]
    C --> D["Identity validation + issuance"]
    D --> E["Deploy certificate + key + chain"]
    E --> F["Runtime verification + evidence"]
    F --> G["Monitor expiry, trust, status, inventory"]
    G --> H{"Which event?"}
    H -->|"Near expiry"| I["Renew/reissue + rollout/reload + retest"]
    H -->|"Key leak / misissuance"| J["Contain, revoke, reissue, investigate"]
    H -->|"Service retired"| K["Retire cert/key, remove trust/access"]
    I --> F
    J --> F
    K --> L["Archive records per policy + update inventory"]
~~~

Actual lifecycles are rarely strictly linear. A leaf cert might be **reissued due to SAN changes** prior to expiry; a CA might need rollover; a credential might be revoked upon key compromise; a service might use short-lived certificates re-issued automatically multiple times a day.

### 8.1. Distinguishing Actions

- **Renewal:** obtaining a new certificate approaching expiration; keys may be retained or rotated per policy/profile.
- **Rekey/key rotation:** generating/replacing the key pair, requiring certificate updates and key-binding updates.
- **Reissue:** issuing a new certificate due to identity, SAN, issuer, policy changes, or incidents.
- **Revocation:** marking a certificate untrusted prior to expiration via PKI mechanisms; real effectiveness depends on clients/usage.
- **Retirement:** removing cert/key/service from active service; cleaning up trust, logs, and dependent data.
- **CA rollover:** swapping signing chains/trust anchors with compatibility plans and testing.
- **Reload:** ensuring the live process actually adopts the new cert/key/chain rather than holding stale copies in memory.

**Renewed in the CA system does not equal deployed, and deployed does not equal trusted by all clients.**

## 9. Responsibility Assignment and Approval Authority

| Role | Primary Responsibilities |
|---|---|
| **Service/application owner** | Identifies endpoints, data/risk, domains/identities, availability needs, dependencies, and certificate owners |
| **PKI/CA team** | Certificate profiles, issuance/revocation services, CA security, trust governance in scope |
| **Platform/Cloud/SRE** | Key/secret storage, ingress/sidecar/keystore deployment, renewal/reload, monitoring, and rollback |
| **Application/Java team** | TLS/mTLS client behavior, hostname validation, authz, trust configs, and regression tests |
| **Identity/workload owner** | Justifies entitlement to service names/identities; manages lifecycle upon changes/revocation |
| **Security/GRC/Assurance** | Baselines, evidence contracts, control verification, findings, reporting |
| **Incident response** | Investigates key compromises, misissuance, containment, escalation |
| **Vendor/procurement owner** | Third-party certificate/trust terms and change notifications |
| **Risk owner** | Decides residual risk treatment within authority |
| **Independent assessor/auditor** | Evaluates evidence per assigned scope, methodology, and independence |

### 9.1. Distinguishing Accountability

Listing a service owner in a certificate inventory helps route expiration alerts, yet the **technical owner** operates renewal, the **CA owner** governs issuance policies, and the **risk owner** decides major exceptions. Small organizations may combine roles on one team, while keeping clear **who approves, who executes, and who verifies**.

### 9.2. Sample RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | Service Owner | PKI/CA | Platform | App Team | Assurance | Risk Owner |
|---|---|---|---|---|---|---|
| Define identity, SAN, and criticality | A/R | C | C | C | C | I |
| Approve profile and CA trust | C | A/R | C | C | C | I |
| Generate/protect workload keys | C | C | A/R by design | R if self-managed | C | I |
| Issue and revoke certificates | C | A/R | R automation | C | I | I |
| Deploy/reload/rollback | I | C | A/R | R app checks | C | I |
| Test endpoints/mTLS | C | C | R | A/R by scope | C | I |
| Collect and review evidence | C | R | R | R | A/R or assessor | I |
| Accept residual risk | C | C | C | C | C | A/R |

This table is an organizational example. When multiple teams share execution, establish **one true accountable owner** per service/control and clear escalation rules.

## 10. Certificate Inventory: Know What Exists to Manage It

### 10.1. Why Inventory Matters

An organization may possess:

- Certificates on public load balancers/ingress.
- Certificates on reverse proxy hosts or Java application servers.
- mTLS leaf certs in sidecars, containers, or service meshes.
- VPN, device, agent, CI/CD, and API gateway certificates.
- Database, message broker, and search/monitoring certificates.
- Private root/intermediate CAs and trust bundles.
- Code-signing certificates and release signing keys.
- Vendor endpoint certificates relied upon by applications.
- Legacy certificates lingering in images/keystores or batch jobs.

Inventorying only certificates purchased from one public CA will omit numerous internal certificates.

### 10.2. Inventory Record Fields

| Field | Purpose |
|---|---|
| **Certificate/asset ID** | Stable internal ID; distinguishes service from certificate instance |
| **Fingerprint, issuer, serial** | Identifies the specific certificate in use |
| **Subject, SAN, EKU, KU** | Identifies subject identity and intended uses |
| **Validity and renewal horizon** | Enables tracking ahead of expiration |
| **Key algorithm/properties** | Reconciles against baseline/key custody; never store private key |
| **CA/profile/trust anchor** | Issuance source and trust policy |
| **Environment and endpoint** | URL/host/port/service/workload/cloud account/region |
| **Deployment location** | Ingress, JVM keystore, sidecar, HSM, or secret reference |
| **Service, technical, risk owners** | Decision and operational authority |
| **Automation/renewal mechanism** | ACME, managed service, internal issuer, or manual |
| **Dependencies/client population** | Which clients must trust the certificate/CA |
| **Certificate state** | Requested, issued, deployed, expiring, revoked, retired, etc. |
| **Last runtime verification** | Actual test outcome, scope, time, tool |
| **Alert and escalation route** | Who responds to failed renewals/expiry/compromise? |
| **Linked evidence/findings** | Traces conclusions, remediation, and exceptions |

Never place private keys, passwords, or recovery secrets into the inventory. If recording secret references, govern access to the secret store by role.

### 10.3. Inventories Can Become Orphaned

A certificate remaining on a legacy ingress whose owner/team disbanded poses a risk because nobody receives alerts or rotates keys. Handling steps:

1. Verify live endpoints and actual traffic flows, not just CN names.
2. Identify service and data criticality plus dependent clients.
3. Assign an interim owner and constrain exposure if needed.
4. Identify the CA/renewal mechanism and remaining validity.
5. Assess private key access, trust stores, and certificate usage.
6. Choose ownership restoration or controlled retirement.
7. Record removal/revocation evidence and confirm no other services break.

### 10.4. Discovery and Reconciliation

Combine:

- Exports from public/private CAs and certificate managers.
- Cloud/ingress, Kubernetes secret/cert manager, and load balancer inventories.
- Controlled JVM keystores and secret/certificate references.
- TLS scanning against **organization-owned and authorized endpoints**.
- Service registries/CMDBs and deployment inventories.
- Code-signing/key management records.
- Runtime telemetry from app clients, synthetic probes, and logs.

**No single source is guaranteed complete.** Assurance programs must reconcile CA-issued inventories against actually deployed certs, as well as live endpoints against service registries.

## 11. Issuers, Certificate Profiles, and Policies

### 11.1. Selecting a Purpose-Fit CA

A public service usually requires certificates matching clients' trust ecosystems; an internal workload may use a private CA or organization-managed identity issuer. Never force all services onto **the same CA** or same profile purely for operational simplicity.

Evaluate:

- Which CAs does the client population trust?
- At what level is identity/domain validation performed?
- Are SAN, EKU, key algorithm, validity, and issuance authority constraints needed?
- Where are private keys generated/protected?
- Can renew/revoke/reissue be automated and measured?
- How does CA compromise or CA downtime impact systems?
- Are there legal/contractual requirements on certificate types or providers?
- How are CA rollovers and trust bundle distributions designed?

### 11.2. Certificate Profile

A **certificate profile** specifies permitted attributes and constraints for a certificate class, such as:

- Identity type: public DNS server, internal service, client identity, code signing.
- Source and method of pre-issuance identity verification.
- Allowed subjects/SAN patterns, namespaces, tenants, and ownership.
- Approved key algorithms/sizes/curves and private key storage mechanisms.
- EKU/KU, basic constraints, CA vs. leaf, and validity policy.
- Policies for renewal/reissuance/key rotation/revocation.
- Approval, auditing, rate/abuse controls, and separation of duties.
- Monitoring/response for misissuance.

Avoid encoding a single lifespan/algorithm as a permanent rule for every environment. Requirements evolve with **client compatibility, baselines, CA rules, and applicable obligations**. Operational records must cite approved profile versions.

## 12. Enrollment, CSR, and Certificate Issuance

### 12.1. Who Can Request a Certificate?

A certificate request requires a **service/identity owner** and a process verifying entitlement to the requested identity. For public endpoint DNS names, issuers must validate domain control per policy and applicable rules; for private PKI, the organization must verify entitlement to the identity/namespace.

**Insufficient conditions:**

- A client puts a service name into a CSR and gets approved by default.
- Anyone holding temporary DNS access is treated as permanent owner of all domains.
- A CI/CD runner can request any SAN across the company.
- The CA checks only that the CSR is signed without verifying the requester's identity entitlement.
- Issuing certificates via chat messages lacking policy-required approvals/evidence.

A CSR proves possession of the matching private key, yet **does not prove ownership of a domain, service, or business identity**.

### 12.2. Issuance Flow

1. **Request:** service ID, subject, SAN, purpose, environment, owner, and needed lifespan.
2. **Policy/profile:** determines CA, algorithm, usage, validity, and key protection rules.
3. **Identity validation:** verifies entitlement to request the name/namespace or domain.
4. **Key generation:** creates private key in an approved mechanism with export controls.
5. **CSR/enrollment:** submits public key and request attributes to the issuer.
6. **Approval/issuance:** CA applies policy, signs certificate, and writes audit logs.
7. **Distribution:** certificate/chain reaches target; private keys never travel via tickets or unapproved channels.
8. **Deployment/reload:** app/ingress loads the right key, leaf cert, and chain.
9. **Verification:** inspects served certificate, trust chain, identity, purpose, and client behavior.
10. **Record:** logs issuer, serial, fingerprint, owner, approval, evidence, and review period.

### 12.3. Issuance Tests

- Requests for SANs **outside authorized namespaces** must be denied.
- Unauthorized requesters cannot request certificates for another team's service.
- Issued certificates must match SAN, KU/EKU, validity, and issuer per profile.
- Private keys are generated/protected under approved key custody.
- A newly Issued certificate is not treated as Deployed/Loaded.
- Issuance and reissuance carry traces, owners, and reconciliation capability.
- Misissuance triggers containment, revoke/reissue, and incident workflows.

**Testable claim:** only approved requests received identities in namespace X during period Y. Inspect **issuance event populations**, approval records, and negative tests, not merely one valid sample CSR.

## 13. Private Key Protection and Key Custody

### 13.1. Private Keys Are Critical Cryptographic Assets

A certificate with a valid chain can still be abused if its private key is copied. Controls typically require:

- Key generation using baseline-compliant libraries, algorithms, and random sources.
- Restricting private key usage to scoped workloads/owners.
- Never hardcoding private keys/keystore passwords in repositories, images, logs, or tickets.
- Restricting permissions on files, secret stores, backups, dumps, and admin tools.
- HSMs/managed key services or non-exportable keys commensurate with impact.
- Segregating create, approve, distribute, use, revoke, and review privileges by risk.
- Rules for key reuse, rotation, key loss, compromise, and decommissioning.
- Service recovery plans upon key loss without casually duplicating keys.
- Audit logging for sensitive operations and handling suspected leaks.

### 13.2. Do Not Confuse Public Certificates with Private Keys

| Artifact | Sensitivity | Controls |
|---|---|---|
| Public leaf certificate | Normally public; may reveal service metadata | Integrity, accurate chain/identity |
| Root/intermediate certificate | Public in many models | Permission to **trust** must be approved |
| CSR | Normally contains public key and request info, no private key | Identity validation and metadata protection |
| Private key | Secret | Key custody, access limits, rotation, incident response |
| Keystore containing private key | Secret even though file also holds public certs | Protect file/password and runtime |
| Trust store | Typically holds public certs | Protect integrity and anchor modification rights |
| HSM credential/PIN/keystore password | Secret | Secret management, access/audit |
| Certificate fingerprint | Public identifier | Reconciliation only; does not replace TLS validation |

**File extensions do not guarantee contents:** PEM files can hold private keys, and PKCS#12 files typically bundle keys and certificates. Never upload any PEM bundle to ticketing systems without inspecting for sensitive contents.

### 13.3. HSMs Do Not Eliminate Assurance Duties

HSMs or managed key services can block key export and support auditing. Still verify:

- Who can request **signing** or **issuance** for identities?
- Can keys be misused for out-of-policy purposes?
- Are proposers, approvers, and executors of high-privilege actions separated?
- Is HSM access reviewed and monitored?
- When the HSM is unavailable/compromised, how do issuance and recovery work?
- Do backups/replication expand blast radius?
- Does provider evidence cover the **scope, period, key types, and operations** needed for conclusions?

Saying "the key sits in an HSM" supports only **one part** of a control claim.

### 13.4. Key Reuse and Blast Radius

When one private key/certificate serves multiple services, losing control at one endpoint compromises others. Shared SAN certificates or centralized key distribution may have operational reasons, yet must balance **blast radius, distribution privileges, compatibility, key rotation, and isolation capability**. Never assume one pattern fits every system.

## 14. Trust Stores, Keystores, and Java Applications

### 14.1. TLS Can Terminate in Multiple Places

In Java systems:

- Reverse proxies/load balancers may terminate TLS ahead of Java backends.
- Java servers may terminate TLS directly via keystore/SSL settings.
- Outbound Java HTTP clients need trust anchors to verify remote servers.
- mTLS may require peer identity certificates/private keys and peer trust stores.
- Sidecars/service meshes may handle mTLS outside the JVM process.
- JDK/runtime versions, frameworks, and native proxies may use distinct trust settings.
- Replacing a keystore file on disk **does not guarantee** the JVM/proxy loaded the new certificate.

Accurate assessment requires identifying **actual TLS endpoints**, runtime configurations, and client populations—not merely a file path in config.

### 14.2. JKS, PKCS#12, and Managed Secrets

**JKS** is a Java-specific keystore format; **PKCS#12** is a container format able to hold private keys and certificates. Default behaviors, cryptography, and compatibility depend on Java/tool versions. Choose per policy and interoperability needs, rather than assuming "JKS is always better" or "PKCS#12 is automatically safer."

In the cloud, keys may live in secret managers, KMS/HSM, or proxies. Reviewing a JVM keystore then won't necessarily cover active server TLS.

### 14.3. Trust Store Changes Are Security Changes

When a Java HTTP client throws a certificate error, never blindly append a CA to the trust store just to silence errors. Instead:

1. Check issuer, chain, SAN, SNI, system clock, and expected trust anchor.
2. Distinguish a server sending an incomplete chain from a client lacking a valid CA.
3. Confirm authority and approvals before adding a trust anchor.
4. Assess blast radius across all connections sharing that trust store.
5. Test valid connections **and negative tests** with wrong chains/names.
6. Retain config/version/build/deployment evidence and rollback plans.

**Never use trust-all verifiers or disable hostname verification in production.** Test exceptions must remain isolated and verified not to leak into releases.

## 15. Renewal, Rotation, and Zero-Downtime Rollout

### 15.1. Expiry Must Be Observed from Real Clients

A CA manager reporting a certificate as Renewed does not prove endpoints serve the new cert. Load balancers, pods, JVMs, or sidecars may still hold the old certificate in memory.

Distinguish:

| State | Meaning | Evidence |
|---|---|---|
| **Issued** | CA signed the certificate | Issuance record, serial/fingerprint |
| **Available** | Cert/chain and key material staged per policy | Secret reference/version |
| **Deployed** | Deployment/config updated | Change/release event |
| **Loaded/served** | Live runtime serves the intended certificate | TLS handshake/fingerprint probe |
| **Trusted by clients** | Critical client populations verify cleanly | Client tests, handshake telemetry |
| **Old version retired** | Old cert/key no longer used out of policy | Scans, secret cleanup, revoke where needed |
| **Renewal mechanism healthy** | Job continues issuing/rolling out reliably | Health and failure alert evidence |

### 15.2. Renewal Does Not Automatically Equal Key Rotation

**Renewal** produces a new certificate, potentially reusing the old key pair or generating a new one per profile. **Rekeying** swaps the private/public key pair. **Reissuance** may result from SAN, issuer, profile, compromise, or identity changes. Record exact operations—never infer key rotation solely from a new serial number.

### 15.3. Suggested Rollout Workflow

1. Inventory endpoints, owners, and dependent client groups.
2. Issue the new cert per profile, verifying ownership and key custody.
3. Deploy to a subset/canary if architecture permits.
4. Verify **served cert**, chain, SAN, TLS version/policy, and mTLS if applicable.
5. Test critical clients, including diverse in-scope Java runtimes.
6. Continue rollout while monitoring handshake failures, traffic, and errors.
7. Confirm every instance/pod/region serves the new cert.
8. Retire old certs, revoke if needed, and dispose of secrets per policy.
9. Update inventory, evidence, and reassess residual risk.

### 15.4. CA Rollover and Trust Migration

When changing CAs/roots, distribute **new trust anchors to clients first**, verify during a compatibility window, then swap leaf chains. Only after clients are verified trusting the new chain should legacy trust be removed per plan.

Account for embedded/legacy clients, older JVM runtimes, private meshes, offline workloads, and third-party clients. Neither drop old CAs abruptly before knowing client dependencies nor keep untrusted CAs indefinitely.

## 16. Revocation and Certificate Status

### 16.1. Revocation Is Not Self-Enforcing on Every Client

**Certificate revocation** means the issuer or trust system signals a certificate should no longer be trusted prior to `Not After`, e.g., due to key compromise, mis-issued identity, or service decommission. Actual impact depends on **how clients check certificate status**.

A certificate listed on a CRL may still be accepted if a client skips CRL/OCSP checks in certain configurations. Never take a "Revoked" screenshot in a CA console as proof all endpoints/clients stopped trusting it.

### 16.2. Common Mechanisms

| Mechanism | Meaning | Assurance Question |
|---|---|---|
| **CRL** | Issuer-signed list of revoked certificates | Do clients fetch it, and how do caching and fail modes behave? |
| **OCSP** | Queries certificate status via an OCSP responder | Do clients check responses and handle timeouts? |
| **OCSP stapling** | Server sends status response inside handshake when supported | Do clients consume/verify it; what does policy require? |
| **Short-lived certificate** | Caps how long an old certificate remains valid | Are automation/rekey/issuance reliable? |
| **Trust anchor removal** | Clients stop trusting a specific issuing source | Blast radius, rollback, compatibility? |
| **Identity/authorization revocation** | Revokes service/actor access at the application tier | Even if cert stays valid, does authz block it? |

### 16.3. Soft Fail and Hard Fail

- **Hard-fail:** rejects connections if required status checks cannot be completed.
- **Soft-fail:** may proceed when status responders are unreachable.
- **No online check:** relies on validity periods, trust anchors, identity, or alternative controls.

Each approach trades off availability against blocking revoked certificates. **Never impose one rigid rule** on every client. Define requirements by risk, test real behavior, and document limitations.

### 16.4. Upon Key Compromise

1. Determine affected keys, certificates, endpoints, and potential accessors.
2. Preserve evidence and execute containment.
3. **Never renew using the compromised private key**.
4. Generate new keys from trusted sources and issue new certificates.
5. Deploy/reload and verify chains/identities and clients.
6. Revoke old certs and add compensating controls where clients skip revocation checks.
7. Rotate linked credentials/permissions if lateral risks exist.
8. Reconcile logs, issuance events, and key-sharing systems.
9. Remove illicit private key copies; update inventory/incident/risk records.
10. Retest legacy-cert paths against client policies.

## 17. Incident Response for Keys, CAs, and Trust

### 17.1. Possible Incidents

- Private keys/PKCS#12 committed to repositories or sent erroneously.
- Cert issued for a hostname outside the owner's authority.
- Intermediate CA signing key suspected compromised.
- Unapproved CA inserted into a trust store.
- Clients accepting revoked certificates against policy.
- Expired certificate causing API, database, or worker outages.
- Valid mTLS certificate mapped to excessive permissions.
- Artifact signing pipeline suffers signer key exposure.

### 17.2. Response Process and Evidence

**Triage → scope → containment → evidence preservation → impact assessment → revoke/reissue/rekey → deploy/trust changes → retest → post-incident review**.

Record issuers/serials/fingerprints, SANs, key references, service owners, environments, relevant logs, changes, and impacted clients. If a key leaked, **do not assume impersonation definitely happened**, yet never cite "no weird traffic seen" as safety proof when telemetry misses paths.

When third-party notifications or regulatory obligations apply, Security/IR, Legal, Privacy, and risk owners coordinate per established workflows; never derive legal timelines solely from this educational guide.

## 18. mTLS and Workload Identity

### 18.1. What Authentication Layer Does Mutual TLS Add?

In **mutual TLS (mTLS)**, not only does the server present a certificate for the client to verify; the client also presents a certificate and proves private key possession in the handshake per protocol. This supports **bidirectional authentication**.

However, distinguish:

- **TLS identity validation:** certificate chain, validity, purpose, and client/server identities verified.
- **Workload binding:** certificate issued to the exact running service/namespace/identity.
- **Application authorization:** is that service permitted to invoke the specific endpoint, tenant, and action?
- **Lifecycle:** is the service still active and the certificate/key within a valid profile?
- **Monitoring/response:** logging peer identities, denials, authz decisions, and abuse events.

A `report-worker` holding a valid private-CA certificate **does not automatically gain rights to download all student grades**. mTLS authenticates the peer; systems must still enforce authorization per data owner and policy.

### 18.2. Assurance Questions for mTLS

| Domain | What Must Be Proven |
|---|---|
| **CA trust** | Clients/servers trust only design-approved issuers/trust anchors |
| **Client identity** | Certificate SAN/identity maps accurately to the workload |
| **Issuer authorization** | Only authorized workloads can request certificates for that identity |
| **Private key custody** | Keys remain with intended workloads without out-of-policy sharing |
| **Certificate purpose** | EKU/KU and chains match server/client roles per policy |
| **Effective authorization** | Peers cannot use valid certs to cross tenant/function/object boundaries |
| **Endpoint coverage** | Zero plaintext paths or admin ports bypassing controls |
| **Rotation/revocation** | After rotating/revoking identities, access updates per policy |
| **CA rollover** | Both sides receive trust updates and pass verification |
| **Audit** | Peer identities, API actions, and decisions trace reliably |

### 18.3. Critical Negative Tests

1. Client lacking a certificate against an mTLS-enforced endpoint is rejected.
2. Client with a cert from an untrusted CA is rejected.
3. Client with a cert from the right CA but wrong identity/namespace cannot bypass authN/authZ boundaries.
4. Expired certs, wrong EKUs/identities, or broken chains are handled properly.
5. Valid client lacking access to another learner/class/tenant is denied.
6. Admin/health/debug/internal ports are verified per policy with no bypasses.
7. During CA trust changes, old/new clients behave cleanly throughout rollout.
8. Revocation/failure modes are tested where threat models require.
9. Do not check only client certs; clients must still validate server certificates.
10. Logs/evidence tie each test to certificate serials/fingerprints, service versions, and environments.

## 19. Service Meshes, Kubernetes, and Short-Lived Certificates

### 19.1. Workload Certificates in a Mesh

In a service mesh, a control plane or authority can issue identity certificates to workloads; sidecars/gateways manage TLS and auto-rotate certs. Risks to examine:

- Service accounts or namespaces assigned wrong identities.
- mTLS policies applied only partially to ingress/egress paths.
- Sidecar bypasses permitting uninspected connections.
- Overbroad issuer trust or client mappings not bound to tenants.
- Failed rotations causing pods to expire around the same time.
- Retired workloads retaining secrets/certs or application privileges.
- Control plane/CA abuse issuing unauthorized certificates.

**Never look solely at an "mTLS enabled" toggle to conclude all flows are encrypted and authenticated.** Inspect traffic inventories, sidecar/gateway configs, runtime verification, and bypass checks.

### 19.2. Trade-offs of Short-Lived Certificates

Short-lived certificates reduce stale key/cert lifespans in certain models, yet require **dependable automation** and do not protect against a compromised issuer or flawed authorization. Specifically:

- Renewal jobs can fail silently.
- New certs land in secrets without process reloads.
- Client trust stores fail to update on time during CA changes.
- Pods boot while the CA is unreachable.
- Shared keys or overly broad service permissions persist.
- Evidence pipelines fail to capture served cert states.

Renewal frequency and lifespans must reflect profiles/threat models rather than defaulting to one fixed hour/day number for every workload.

### 19.3. Kubernetes Secrets Do Not Automatically Prove Key Protection

If private keys reside in Kubernetes Secrets, verify **RBAC, secret read access, etcd encryption at rest where applicable, namespace isolation, audits, secret rotation, cluster-admin privileges, and deployment controls**. A Secret object name alone does not prove keys are safe from illicit access.

If `cert-manager` or issuer controllers auto-renew, reconcile **issuance records → Secret version → ingress/sidecar reference → actual served certificate → client acceptance**.

## 20. ACME and Issuance/Renewal Automation

### 20.1. What Is ACME?

**Automated Certificate Management Environment (ACME)** is a protocol automating requests, identity/name validation via supported challenges/flows, and certificate issuance/renewal. For public TLS use cases, challenges often verify HTTP or DNS control per profile.

Automation reduces manual toil yet introduces **identity-requesting privileges** requiring strict governance.

### 20.2. Risks of Issuance Automation

| Risk | Indicator | Control |
|---|---|---|
| Leaked ACME credentials | Unauthorized actors request certificates | Secret management, scoped permissions |
| Overbroad DNS API privileges | Controller edits records outside target zones/namespaces | Least privilege and owner reviews |
| Misconfigured challenges | Continuous renewal failures or exposed verification flows | Challenge validation and health monitoring |
| Overbroad SAN requests | Devs issue certs for names outside their service | Profiles and namespace constraints |
| CAA/DNS drift | CA/domain policies altered unexpectedly | DNS change reviews, monitoring |
| Continuous retries | Issuance churn, outages from rate/operational limits | Retry/backoff, test environments |
| Issued yet stale runtime | Green CA dashboard while endpoint expires | Runtime probes and rollout checks |
| CA unavailable | Fails to issue certs in time | Buffers, alerts, recovery plans |
| Unannounced trust change | Clients reject new chains | Client compatibility tests |
| Anomalous issuance | Certs issued for unapproved domains | Issuance/CT monitoring and incident workflows |

**CAA (Certification Authority Authorization)** helps constrain which CAs may issue for public DNS domains where supported. It does not replace DNS credential controls, owner approvals, and monitoring issued certificates.

### 20.3. Automation Does Not Mean Free Issuance for All Identities

In private PKI, if developers can use one API key to request certificates bearing any production service name, identity attestation rights are overly broad. Audit **requester entitlements, namespace restrictions, key custody, and audit trails**.

## 21. Certificate Transparency and Anomalous Issuance

**Certificate Transparency (CT)** provides visibility into certificates logged in public logs within supporting ecosystems. Monitoring CT for domains helps spot:

- New certificates lacking corresponding requests/approvals in inventory.
- Unexpected issuers/SANs.
- Issuance driven by altered DNS/ACME automation.
- Certificates for subdomains unrecognized by service owners.

However:

- CT does not replace pre-issuance identity/domain control checks.
- A certificate appearing in CT does not prove an endpoint serves it.
- Absence from CT does not prove private PKI or mTLS certs do not exist.
- A CT log entry does not prove the private key is protected.
- Alerts require human investigation by issuer, serial, SAN, domain owner, and issuance history.

A CT monitor is only effective alongside a **monitoring owner, triage workflow, domain inventory, false-positive handling, risk-aligned response times, and closure evidence**.

## 22. Code-Signing, Device, and Other Certificate Use Cases

### 22.1. Code-Signing Certificates

Code-signing certificates help verify artifacts were signed by a policy-accepted **key/signing identity** bound to artifact contents. However, they **do not prove** source code is vulnerability-free, builds are reproducible, or pipelines weren't compromised.

Controls to assess:

- Signer identities and signing authorization.
- Private key custody, HSM/managed signers where appropriate.
- Commit/build/artifact digests, approvals, and deployment provenance.
- Whether verifiers actually check signatures.
- How keys/certs are rotated, revoked, and retired.
- Signing timestamps and verification policies for historical signatures.
- Whether the same key can sign artifacts out-of-process.
- Audit logs of signing operations and pipeline account controls.

### 22.2. Historical Signatures

For certain code/document signing systems, past signatures may be validated under policies factoring **signing time, trusted timestamps, chain/revocation status at signing, and bundled materials**. Never assume an expired signing cert today automatically invalidates every legitimate historical signature.

Historical verification rules depend on specific purposes and policies rather than mechanically applying live HTTPS server clock checks.

### 22.3. Device/Client Certificates

A lost device or departing employee may require **revoking/rekeying a client certificate or adjusting server permissions**. A cryptographically unexpired certificate does not mean a user/device remains authorized. Synchronize **identity lifecycles, device registries, certificate inventories, and authorization**.

## 23. Security Assurance for Certificate Management

### 23.1. From Certificate Inventory to Assurance

An organization may track 10,000 certificates, boast low expiration rates, and run auto-renewing ACME services. Yet proving security objectives requires knowing:

1. Which certificates belong to **production and critical assets**?
2. Which certificates are **actually served live**?
3. Do endpoints and clients **verify identities, chains, and purposes properly**?
4. Were certificates issued by **the right issuers** via proper approvals and identity proofing?
5. Are private keys **protected and lifecycle-managed**?
6. Are rotation/revocation **executed** as designed?
7. Which clients, proxies, JVMs, devices, and vendor links lack evidence?
8. When defects arise, how do findings and risk owners decide?

Inventory is the **starting point of scope**, not proof every control passes.

### 23.2. Example Control Statements

| Control ID | Objective | Control Statement | Owner |
|---|---|---|---|
| CERT-CTRL-01 | No ownerless critical endpoints | All in-scope TLS/mTLS services have certificate, identity, owner, and expiry metadata | Platform + service owners |
| CERT-CTRL-02 | No wrong-identity issuance | Issuance follows validated ownership, approved CAs/profiles, and audits | PKI/CA |
| CERT-CTRL-03 | Key protection | Private keys generated/stored/used only in approved mechanisms under least privilege | PKI/Platform |
| CERT-CTRL-04 | Accurate peer identity | TLS clients/servers enforce trust chains, SAN/purpose, and policy without disables | App/Platform |
| CERT-CTRL-05 | Zero outages from known expiry | Renew/reissue and runtime rollout occur within policy windows | SRE/Platform |
| CERT-CTRL-06 | Curb old cert/key abuse | Revocation/rekey/identity retirement executed and tested appropriately | PKI/Identity |
| CERT-CTRL-07 | mTLS cannot exceed business rights | Peer identity mapping and authz scope are enforced | App + service owners |
| CERT-CTRL-08 | Governed trust anchors | Adding/removing CAs and rollovers require approval, tests, evidence, and rollback | PKI/Security |
| CERT-CTRL-09 | Monitoring and response | Cert health/issuance anomalies and key compromises are detected and handled | SecOps/Platform |
| CERT-CTRL-10 | Trusted artifact release | Signer identity, key custody, and verification trace back to builds | Release Engineering |

These are **illustrative internal control IDs**, not clauses from an external standard.

### 23.3. Design, Implementation, and Operating Effectiveness

| Layer | Question | Evidence | Cannot Substitute For |
|---|---|---|---|
| **Design** | Do policies, CA topology, profiles, trust boundaries, and rotation/revocation plans match risks? | PKI design, threat model, cert baseline, RACI | Does not prove runtime deployment |
| **Implementation** | Are live cert/key/chain/trust settings accurate on endpoints/clients? | Runtime probes, config/keystore inspection, validation tests | One snapshot does not prove full-period operation |
| **Operating** | Did issuance, renewal, reload, monitoring, revocation, and incident controls run reliably over the period? | Job histories, rotation records, access reviews, alert tests, incident/retest | Does not cover uninventoried endpoints |

A policy stating "all certificates auto-renew prior to expiry" states only an **expectation**. Operating effectiveness evidence must show the mechanism **actually worked**, or at least provide health/negative test evidence supporting the stated claim.

## 24. Claim–Argument–Evidence (CAE) for Certificate Assurance

### 24.1. Sample Claim for a Production API

> Within the scope of listed production HTTPS endpoints of the learning platform and the defined assessment period, server certificates are issued to verified identities and purposes, deployed with appropriate chains/trust, monitored, and renewed per policy; deviations and evidence gaps are reported separately.

### 24.2. Argument

1. A complete endpoint inventory exists, reconciled across service registries and discovery.
2. Certificate identities/SANs/issuers/profiles tie to approved owners and identities.
3. Private keys are protected under key custody baselines with audits for sensitive actions.
4. Runtime endpoints serve accurate certificates/chains; key clients verify properly.
5. Automated renewal/reissuance or manual workflows have alerts, owners, and runbooks.
6. Post-rollout, old certificates/trust changes are controlled.
7. When compromise/revocation occurs, tests and response capabilities exist.
8. Assessors inspect evidence rather than substituting approvals for technical validation.

### 24.3. Evidence

- Service/domain/endpoint inventories and owners.
- CA issuance logs, serials/fingerprints, identity validation/approvals.
- Certificate profiles, key custody/access reviews, sanitized secret references.
- TLS client/server runtime probes, SAN/chain/purpose validation results.
- Keystore/trust-store versions and deployment mappings.
- CI/CD/config changes, reload/renewal job logs, and alerts.
- CA rollover, revocation/rekey test reports, and incident records.
- Exception/finding/remediation/retest histories.
- Assessment report specifying **scope, period, clients, limitations, and reviewer**.

### 24.4. Scope of Conclusions Must Be Exact

If public ingress was checked yet database mTLS wasn't, never write "all connections are authenticated with valid certificates." If the CA manager shows a newly issued cert yet runtime endpoints remain unprobed, evidence does not support **loaded/served**. If renewal logs are missing for the full period, record an **operating evidence limitation** rather than extrapolating steady automation from one currently valid cert.

A properly scoped claim noting exceptions is far more credible than an unsubstantiated "100% certificate compliant" assertion.

## 25. Evidence Standard for Certificate Management

### 25.1. Evidence Must Prove the Right Claim

| Attribute | Question to Reconcile | Example Insufficient Evidence |
|---|---|---|
| **Relevance** | Does the artifact prove issuance, key custody, trust validation, or runtime expiry? | Policy PDF cited to prove a cert is loaded live |
| **Scope** | Which endpoints, ports, regions, pods, JVMs, client groups were tested? | Testing one public domain while skipping internal mTLS |
| **Completeness** | Does inventory span public/private CAs, meshes, clients, devices, signing keys? | CA export from only one issuer |
| **Freshness/period** | Does evidence match current release/time and assessment period? | Old certificate screenshot prior to deploy |
| **Provenance** | Are tool, source, collector, hostname/SNI, timestamp, and config clear? | Certificate file with unknown endpoint origin |
| **Integrity** | Can content tampering be detected and traced to originals? | Edited metadata lacking audit history |
| **Reliability** | Did probes verify chain/name/purpose and error handling accurately? | Tool checking only `Not After` without trust checks |
| **Representativeness** | Do samples span critical client groups and CAs/algorithms? | Testing one new JVM while skipping legacy clients in use |
| **Repeatability** | Can peers reproduce collection and compare expected/actual? | "SRE checked and looks fine" without methodology |
| **Confidentiality** | Does evidence leak private keys, passwords, secrets, or sensitive internals? | Attaching PKCS#12 plus password in a ticket |

### 25.2. Minimum Evidence Metadata

Each record should capture:

1. **Evidence ID, claim/control/risk IDs**.
2. **Service, hostname, port, environment, region/pod/client** in scope.
3. **Certificate identity:** issuer, serial, fingerprint, SAN, EKU, and validity metadata—never keys.
4. **Trust source:** CA/profile/trust anchor version.
5. **Period and timestamps:** event time, collection time, timezone, assessment period.
6. **Method/tool:** command/script, client/JDK/proxy versions, expected behavior.
7. **Certificate deployment mapping:** secret version, config, commit, build, release.
8. **Expected and actual:** chain/name/purpose/expiry/revocation/handshake behavior.
9. **Owner and reviewer:** who produced evidence, who reviewed and decided.
10. **Exclusions/limitations:** unassessed endpoints or client populations.
11. **Linked findings/retest:** deviations, remediation, and re-verification.
12. **Data handling:** sensitivity level, storage location, and record retention.

### 25.3. Sample Certificate Assurance Record YAML

This sample contains **hypothetical educational values**, not live production test results.

~~~yaml
evidence_id: EVD-CERT-LEARNING-API-001
claim_id: CLAIM-CERT-PROD-01
control_ids:
  - CERT-CTRL-01
  - CERT-CTRL-04
  - CERT-CTRL-05
scope:
  service_id: "learning-api"
  environments: ["production"]
  endpoints:
    - "api.learning.example:443"
  clients:
    - "browser-population"
    - "approved-java-clients"
  exclusions:
    - "legacy-internal-batch-path-pending-assessment"
owners:
  business_service_owner: "Learning Platform Owner"
  technical_control_owner: "Platform SRE"
  certificate_issuer_owner: "Approved PKI or managed CA"
  evidence_reviewer: "Security Assurance"
expected:
  - "Certificate matches approved DNS identity"
  - "Chain and intended purpose validate for client population"
  - "Certificate is valid and served by actual TLS endpoint"
  - "Renewal/rotation can be completed before expiry by policy"
  - "Old certificate is retired according to rotation plan"
sources:
  - "Certificate inventory and CA issuance records"
  - "TLS runtime probe with SNI and hostname verification"
  - "Keystore/secret version and deployment mapping"
  - "Renewal job, alerts and rollback runbook"
  - "Negative chain/hostname trust tests"
  - "Revocation and incident records when relevant"
cert_identity:
  issuer: "Populate from actual approved certificate"
  serial: "Populate from actual approved certificate"
  sha256_fingerprint: "Populate from runtime evidence"
  san: ["api.learning.example"]
  key_reference: "Protected secret reference, no private key"
assessment:
  period: "Set real period when assessed"
  status: "Pending validation"
  assumptions:
    - "Client inventory reconciled with service registry"
  limitations:
    - "No claim for legacy path until tested"
triggers:
  - "Renew/reissue/rekey or CA rollover"
  - "Hostname, TLS config, client or trust-store change"
  - "Key exposure, misissuance or TLS incident"
~~~

Never pre-populate status as "Pass" before verification. Having the right SAN inside YAML does not prove the endpoint serves it.

### 25.4. Do Not Collect Private Keys as Audit Evidence

Assessors must not ask engineering teams to send private keys/keystore passwords to "verify matching keys." Verify **public certificate/key correspondence via suitable mechanisms, configs, key references, access controls, and test handshakes** without copying private keys. For non-exportable HSM keys, prove key control via authorized operations/tests and audits.

## 26. Test Matrix for Certificate Assurance

| Test ID | Risk / Control | Check | Expected |
|---|---|---|---|
| CERT-T01 | Certificate inventory | Reconcile service registry, endpoints, and CA records | All critical endpoints have owner/cert records or logged gaps |
| CERT-T02 | Runtime expiry | Inspect live cert on host/SNI/port | Valid Not Before/Not After per policy |
| CERT-T03 | SAN/hostname | Connect with valid and mismatched names in test env | Valid trusted; wrong name rejected |
| CERT-T04 | Chain/trust anchor | Verify chain to approved trust store | Untrusted CAs rejected |
| CERT-T05 | Key usage/EKU | Compare cert profile against server/client role | Wrong-purpose certs rejected |
| CERT-T06 | Issuance authorization | Request out-of-scope SAN | CA/issuer denies and audits |
| CERT-T07 | Key custody | Review secret/HSM/keystore permissions | Only authorized identities can use keys |
| CERT-T08 | Renewal/reload | Rehearse renewal and rollout | Live endpoint serves new cert; clients succeed |
| CERT-T09 | Revocation behavior | Simulate revoked cert in authorized test scope | Clients react per specific policy |
| CERT-T10 | mTLS missing cert | Call mTLS-required endpoint without client cert | Denied at TLS boundary |
| CERT-T11 | mTLS unauthorized identity | Valid cert belonging to out-of-scope service | Does not bypass authorization |
| CERT-T12 | Session/connection lifetime | Test long-lived connections across cert rotation | Behavior matches reconnect/rotation design |
| CERT-T13 | Trust-store change | Modify anchor per approval/rollout | Proper trust passes; wrong-CA test fails |
| CERT-T14 | CA rollover | Distribute new bundle, transition leaf chains | Supported client groups remain valid |
| CERT-T15 | Expiry alert | Synthetic near-expiry event and renewal error | Alerts reach owners; ticketing/escalation works |
| CERT-T16 | Compromise response | Tabletop key leak/misissuance | Owners, rotate/revoke/retest defined and rehearsed |
| CERT-T17 | Code signing | Verify artifact signature and identity | Non-compliant signer artifacts rejected |
| CERT-T18 | Device/service retirement | Retire identity/certificate | Legacy access terminated per policy |
| CERT-T19 | Private PKI audit | Review CA permissions, logs, profiles, key controls | Zero unaddressed out-of-policy issuances |
| CERT-T20 | Legacy endpoint | Discovery scan vs. owners/renewal | Unmanaged endpoints yield findings or clear scoping |
| CERT-T21 | Clock skew | Test validity boundaries | Validation honors expiry and timestamps |
| CERT-T22 | Runtime drift | Compare CA-issued cert to live ingress/JVM/pod | Mismatches caught; no false pass |
| CERT-T23 | Monitoring health | Intentionally fail probe in test | Monitoring alerts loss of visibility instead of 0 errors |
| CERT-T24 | Certificate/key misbinding | Load mismatched cert and key in test env | Deploy/handshake fails with alert |
| CERT-T25 | Certificate purpose/identity | Client from valid CA but different endpoint identity | Hostname/peer mapping rejected |

### 26.1. Positive and Negative Testing

**Positive tests** verify valid clients connect to intended endpoints under required policies, protecting availability and correctness.

**Negative tests** attempt untrusted chains, wrong hostnames, wrong purposes, expired/revoked certs, missing client certs, or valid certs **lacking application authorization**. Only combining both sides proves policies are neither too strict (causing outages) nor too permissive (allowing spoofed acceptance).

### 26.2. Testing Fail Modes

Assurance models must ask:

- Are expired or wrong-identity certificates **rejected**?
- If the CA/status responder is unreachable, what does the client do?
- When a trust store misses an intermediate/root, does the client improperly fall back?
- When a renewal job fails, do alerts fire early enough to fix?
- When new CA trust isn't rolled out yet, is there a safe rollback?
- When a client cert is valid yet its role/service is revoked, does the app **deny**?

Test inside controlled, authorized environments; never break real user production connections merely for drills.

### 26.3. Sampling and Coverage

No fixed percentage fits every PKI. Across numerous endpoints, combine **continuous runtime probes**, config sampling across equivalent groups, canary testing, and deep checks on critical services. Never generalize from one tested load balancer to separate JVMs, native agents, or services if trust settings/versions differ.

## 27. Tools and Commands for Certificate Inspection

The examples below use **hypothetical domains and files**. They aid inspection in environments you own or are authorized to test, **not as mandatory live commands against student systems**.

### 27.1. Reading a Public Certificate File with OpenSSL

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -serial -dates
openssl x509 -in server.crt -noout -fingerprint -sha256
openssl x509 -in server.crt -noout -ext subjectAltName
openssl x509 -in server.crt -noout -ext keyUsage
openssl x509 -in server.crt -noout -ext extendedKeyUsage
~~~

Options depend on OpenSSL versions and present extensions. If an extension is absent or unprinted, review the profile or use appropriate tools rather than assuming an error across every use case.

**What this proves:** certificate bytes in the file hold specific fields. **What remains unproven:** whether production loads that certificate, private keys are protected, or clients trust the chain.

### 27.2. Checking Expiration Window

~~~bash
# 2,592,000 seconds equals an illustrative 30 days.
# Exit code indicates whether the certificate remains valid after this window.
openssl x509 -in server.crt -noout -checkend 2592000
~~~

This is a **point-in-time validity check**; it ignores SAN, chains, usage, revocation, or endpoints serving the cert. Thirty days is an **illustrative parameter**; set thresholds per policy and remediation lead times.

### 27.3. Inspecting the Live Served Certificate

~~~bash
# Replace hostname with a real endpoint within authorized test scope.
openssl s_client \
  -connect api.learning.example:443 \
  -servername api.learning.example \
  -verify_hostname api.learning.example \
  -verify_return_error \
  -showcerts
~~~

Reconcile chain, served leaf, issuer, fingerprint, and name; check trust against the target client's actual store. Results from one host running OpenSSL **do not guarantee every browser/JVM/embedded client** behaves identically, and a successful handshake does not prove application authorization.

### 27.4. Checking Path Validation Against an Approved CA Bundle

~~~bash
openssl verify \
  -CAfile approved-root.pem \
  -untrusted approved-intermediates.pem \
  server.crt
~~~

Verification against given root/intermediates supports **chain trust under the tool's conditions**. Do not treat it as automatic proof of hostname, revocation, full TLS handshake, or runtime endpoints. Purpose/hostname flags and separate checks may be required per policy.

### 27.5. Inspecting Certificates/Keystores with keytool

~~~bash
# Print public certificate.
keytool -printcert -file server.crt -v

# List entries inside a PKCS#12 keystore you are authorized to manage.
# The tool may prompt interactively for a password.
keytool -list -v \
  -storetype PKCS12 \
  -keystore service-identity.p12
~~~

**Never pass real passwords on command lines, in source code, or in log files** to run examples. Output can expose service metadata, aliases, paths, and organization details; restrict where reports are stored. Keytool listings do not prove runtime uses the matching entry.

### 27.6. Java HTTPS Client: Prefer Default Validation

Standard Java example demonstrating default TLS client behavior **without installing an accept-all TrustManager**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class LearningApiHealthCheck {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.learning.example/health"))
                .GET()
                .build();

        // TLS certificate, chain, and endpoint identity are
        // handled by HTTPS implementation and trust configuration.
        // Do not replace with trust-all or disable hostname checks.
        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status = " + response.statusCode());
    }
}
~~~

This illustrates **a single HTTPS request**, omitting full timeout handling, observability, application authorization, and business logic. Trust behavior depends on JDK, trust configuration, and environment. Runtime testing must cite exact **JVM and endpoint versions**.

### 27.7. Parsing X.509 in Code Is Not Path Validation

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

public final class CertificateMetadata {
    public static void main(String[] args) throws Exception {
        try (InputStream in = Files.newInputStream(
                Path.of("server.crt"))) {
            X509Certificate cert =
                (X509Certificate) CertificateFactory
                    .getInstance("X.509")
                    .generateCertificate(in);

            System.out.println("Subject: " +
                    cert.getSubjectX500Principal());
            System.out.println("Issuer: " +
                    cert.getIssuerX500Principal());
            System.out.println("Not after: " +
                    cert.getNotAfter());
            System.out.println("SAN: " +
                    cert.getSubjectAlternativeNames());
        }
    }
}
~~~

**Warning:** `CertificateFactory` **only parses certificates** here; it sets no trust anchor, executes no PKIX path validation, and checks neither hostnames nor revocation. Never use this output to mark an endpoint "trusted."

## 28. Case Study: Certificate Lifecycle for a Java Learning Platform

### 28.1. Context

The learning platform comprises:

- Public HTTPS API for web and mobile.
- Java Learning API running behind an ingress/load balancer.
- Java Report Worker handling export jobs.
- PostgreSQL/managed database with TLS.
- An internal certificate issuer provisioning workload identities.
- Partner analytics called over HTTPS.
- CI/CD signing release artifacts.
- Cloud secret manager and certificate automation.

Leadership asks: **"How do we prove connections and identities are governed by policy-compliant certificates, won't expire unexpectedly, and a leaked key can be handled?"**

### 28.2. Data Flow and Trust Boundaries

~~~mermaid
flowchart LR
    B["Browser / Mobile"] -->|"HTTPS server TLS"| I["Public Ingress"]
    I -->|"Internal TLS by design"| A["Java Learning API"]
    A -->|"mTLS workload identity"| W["Export Worker"]
    A -->|"TLS"| D[("Database")]
    W -->|"Private storage / TLS"| O[("Export Objects")]
    A -->|"HTTPS"| V["Analytics Vendor"]
    P["Approved CA / PKI"] -->|"Issue / renew"| I
    P -->|"Issue / rotate"| A
    P -->|"Issue / rotate"| W
    M["Monitoring + evidence"] --> I
    M --> A
    M --> W
~~~

This diagram is an **illustrative architectural pattern**. In reality TLS might terminate elsewhere; verify runtime state rather than guessing from diagrams.

### 28.3. Priority Risk Scenarios

| Risk | Threat Path | Impact |
|---|---|---|
| R-1: Public certificate expires | Ingress keeps serving old leaf despite CA renewal | Web/mobile cannot connect |
| R-2: Wrong SAN/chain | Java/mobile clients reject new endpoint | Outage or teams tempted to turn off validation |
| R-3: Worker identity compromised | mTLS private key leaked or shared | Spoofed worker service, heightened data risk |
| R-4: mTLS mapped too broadly | Valid service cert calls out-of-scope export | Unauthorized data access |
| R-5: Trust store drift | Java service adds unapproved CA | Accepts peers outside trusted sources |
| R-6: CA rollover fails | Old JVMs lack new root | Internal service outage |
| R-7: Monitoring blind spot | Tracks only CA dashboard, ignores runtime | Fails to catch expired live certs |
| R-8: Vendor changed chain | External HTTPS dependency swaps cert/issuer | Connection breaks or handled insecurely |
| R-9: Signing key misuse | Pipeline or signer account compromised | Unauthorized artifacts carry valid signatures |

### 28.4. Building the Control Map

| Control | Technical Implementation | Evidence / Tests |
|---|---|---|
| Certificate inventory | Service registry, CA, cloud, mesh discovery | Inventory reconciliation, owners, and criticality |
| Public TLS identity | Approved SAN/issuer/profile, ingress rollout | Runtime SNI/name/chain tests |
| Internal mTLS identity | Issuer namespace constraints, service mapping | Peer cert and unauthorized identity tests |
| Key custody | Secret/HSM/IAM policies, workload binding | Permissions review, key-handling tests |
| Rotation | ACME/issuer controller, reload mechanism | Job history, fingerprint diffs, client tests |
| Client trust | JVM/proxy truststore approval and rollout | Config versions, wrong-CA/hostname tests |
| Authorization | Report-worker API permissions, tenant checks | Negative export tests, job/file side effects |
| Incident | Key compromise runbook and responders | Tabletop exercise, issue/revoke/retest records |
| Code signing | Signing service policy and release verification | Signed artifacts, build provenance, verifier output |

### 28.5. Renewal Workflow Sequence

Suppose the public ingress certificate is flagged near expiry:

1. Monitoring detects based on **actual served certificate**; ticket routes to service owner.
2. Renewal controller verifies domain entitlement and obtains a new certificate.
3. Certificate/key/chain are staged into the proper secret or managed certificate resource.
4. Ingress rolls out/reloads; each region/instance is checked.
5. TLS probe verifies SNI and expected hostname, logging fingerprint/serial.
6. Representative browser/mobile and Java clients connect successfully.
7. Handshake errors and availability metrics are monitored during rollout.
8. Old secrets/certs are retired per policy and revoked if needed.
9. CA issuance records reconcile against runtime and inventory.
10. Reviewers confirm evidence rather than trusting only a "Renewed" ticket.

**Valid assurance conclusion:** tested endpoints/clients are serving the policy-compliant new certificate at the assessed time and within scope; unprobed paths are documented separately.

### 28.6. Suspected Worker Key Exposure Scenario

A secret holding the `report-worker` mTLS private key is spotted in an old artifact readable by many users.

**Required actions:**

- Assess who could access the artifact and during what window; preserve evidence.
- Restrict permissions and generate a new key pair.
- Issue a certificate for the exact worker identity through the governed issuer.
- Deploy new credentials; confirm worker/API trust the right chain and authz scope.
- Revoke/retire old certificate; if clients skip revocation checks, add compensating controls.
- Verify an actor holding a valid cert without tenant permissions is blocked.
- Inspect logs for abuse indicators; document uncertainty.
- Revoke old secrets, tighten artifact controls, and add regressions/audits.
- Assess residual risk and close the incident per authority.

**Do not** merely renew the certificate with the exposed key, nor claim zero impact from absent anomalous mTLS logs when log coverage is unproven.

## 29. Managing Findings, Exceptions, and Residual Risk

### 29.1. Assessment Statuses

| Conclusion | Condition | Handling |
|---|---|---|
| **Pass/Supported** | Control meets criteria with sufficient in-scope/period evidence | Document claims, limitations, and continue monitoring |
| **Fail/Unsupported** | Evidence shows chain/identity/key/lifecycle violates requirements | Finding, containment, remediation, and retest |
| **Insufficient evidence** | Lacks inventory, runtime tests, logs, client coverage, or credible records | Supplement evidence; never auto-mark Pass |
| **Not applicable** | Target/condition doesn't apply, explained and approved | Save rationale and reassessment triggers |
| **Exception/risk acceptance** | Internal deviation decided within authority under conditions | Track separately; underlying control failure remains |

### 29.2. Finding: Green CA Dashboard Yet Stale Runtime

**Observation:** Issuance system issued a new certificate, yet an ingress instance in a secondary region still serves the expired old certificate.

**Evidence:** endpoint hostname/SNI, served cert fingerprint, timestamp, instance/region mapping, CA issuance record, secret/deployment version, client errors.

**Root causes to investigate:** reload never ran, controller missed target, wrong ingress reference, un-updated secret mount, monitoring looked only at CA status, or target omitted from inventory.

**Remediation:** bound impact if needed, deploy/reload cleanly, add retries/monitoring/alerts, test across all critical instances, reconcile registry, and retest client populations.

**Never close the finding** solely because certificate manager shows Active. Verify **the actual served certificate and clients' ability to validate it**.

### 29.3. Exception: Legacy Client Doesn't Yet Trust New CA

An older client doesn't support the new chain and cannot be upgraded immediately. Operations may propose a migration plan and compensating controls. Records must capture:

- Client and service scope, certificate/CA identities, traffic, and data sensitivity.
- Timeframe, root cause, and evaluated alternatives.
- Impact on availability and trust/security.
- Implemented and tested compensating controls.
- Authorized approvers and applicable obligations.
- Client replacement timeline, monitoring, and review triggers.
- Final rollout/retirement evidence.

**Never solve by disabling hostname verification globally across an application.** When granting a controlled exception, ensure it creates no overly broad trust paths.

### 29.4. Risk Acceptance Does Not Alter Technical Reality

If a certificate chain fails approved criteria, the risk owner may decide **business treatment/impact** within authority, yet the technical test remains Fail. Never treat a signed acceptance as proof of a valid certificate or permission to waive mandatory legal/contractual obligations.

## 30. Continuous Certificate Assurance and Metrics

### 30.1. Continuous Means More Than One Expiration Job

A mature certificate assurance program combines:

- **Inventory reconciliation:** cross-checking CMDB/service registries, live endpoints, CA-issued lists, and secret stores.
- **Runtime health probes:** TLS handshakes, served fingerprints, SANs, issuers, trust chains, expiries, and client compatibility.
- **Issuance anomaly detection:** unauthorized requests, unexpected SANs/issuers, out-of-inventory certs.
- **Key custody monitoring:** secret access, keystore/file access, HSM usage, and permission shifts.
- **Renewal automation health:** job success/failures, retries, target rollouts, and time remaining.
- **Revocation/retirement checks:** no out-of-policy old cert usage; retired service access stripped.
- **Trust-store change reviews:** CA additions/removals, JVM image updates, and CA rollovers.
- **mTLS policy testing:** peer identity mappings, authorization, and bypass coverage.
- **Incident and tabletop drills:** response readiness for key exposure or CA misissuance.
- **Evidence quality checks:** monitors/probes healthy, data sources complete, timestamps/regions explicit.
- **Periodic risk reviews:** updating profiles, algorithms, CA services, dependencies, and scope upon changes.

Checks can run **per release, on schedule, ahead of expiry, post-trust-change, or upon incidents**. Cadence reflects risk; not every check needs running every minute.

### 30.2. Mandatory Reassessment Triggers

- Adding hostnames, SANs, internal services, tenants, regions, or vendor APIs.
- Changing CAs/issuers, root/intermediate trusts, certificate profiles, or algorithms.
- Upgrading JVMs, proxies, ingresses, sidecars, SSL libraries, device clients, or trust stores.
- Creating/retiring workload identities or IAM/service account mappings.
- Adding ACME controllers or changing DNS credentials/records.
- Discovering key exposures, misissuance, or endpoints serving unexpected certs.
- Renewal/rollout/reload failures or TLS handshake incidents.
- New algorithm, policy, or applicable compliance mandates.
- Orphaned certificates or drops in inventory/monitoring coverage.
- Changes to application authorization tied to certificate identities.

### 30.3. Metrics and Caveats

| Metric | Target | Interpretation Caveat |
|---|---|---|
| **% of critical endpoints with owners and inventory** | Accountability | Weak discovery skews the denominator |
| **% of runtime certificates probed cleanly** | Live state coverage | Probing one region doesn't cover everywhere |
| **Critical certs near expiry lacking plans** | Availability prevention | Tracking issued certs alone misses deployed certs |
| **% of renewals verified loaded/served** | Rollout quality | CA status doesn't prove runtime |
| **Overdue failed renew/reload jobs** | Automation recovery | One critical failure outweighs many successes |
| **% of certificate keys with owner/custody policies** | Key material governance | Having an owner doesn't prove effective permissions |
| **% of unauthorized issuance tests denied** | Identity governance quality | Small samples can mask other policy flaws |
| **Count of unapproved trust anchors** | Trust-store hygiene | Must inspect app-embedded trust anchors too |
| **% of mTLS endpoints with peer identity/authz tests** | Service authN and authZ | Configured mTLS doesn't prove zero bypasses |
| **% of client populations passing CA rollover tests** | Compatibility and resilience | One modern JVM doesn't represent embedded clients |
| **Open/overdue cert/key exposure findings** | Residual risk backlog | Few findings may reflect blind spots |
| **% of remediations retested on live targets** | Fix reliability | Ticket Done or Renewed is insufficient |
| **Mean time to detect and contain key compromise** | Incident capability | Excludes undetected incidents |
| **Ownerless/unused certificate instances** | Infrastructure hygiene | Hasty deletion can break hidden dependencies |
| **Open critical evidence gaps** | Unresolved uncertainty | Never score gaps as Pass |

### 30.4. Dashboards Avoiding Fake "100% TLS Green"

A dashboard can show 100% unexpired certificates while missing:

- Uninventoried legacy endpoints.
- JVM clients disabling hostname verification.
- Private keys shared across services.
- mTLS identity mappings permitting out-of-scope access.
- Mismatches between CA-manager certs and live served certs.
- Broken intermediate CAs or out-of-policy CAs in trust stores.
- Services using self-signed certs while clients skip validation.
- Bypassed sidecars or plaintext fallbacks.
- Missing revocation checks where required.

Reports must therefore include **scope, denominators, timeframe, sources, check types, unproven items, and residual risks**.

## 31. Common Mistakes

### "Valid expiration date means the connection is secure"

Insufficient. Check chain/trust, SAN/hostname, purpose, client behavior, key protection, and authorization. A valid-dated certificate may be issued to the wrong identity.

### "A cert signed by a trusted CA works for any name"

No. Hostname/SAN matching, key usage/EKU, and path/identity constraints must be enforced per use case. Trusting a CA does not mean trusting any arbitrary identity it can issue.

### "A signed CSR means the requester owns the domain"

No. A CSR proves private key control, yet separate **domain/identity validation** per profile/CA policy is mandatory.

### "Self-signed roots are untrustworthy—or automatically trustworthy"

Both oversimplify. A trust anchor is accepted via **explicit trust distribution/policy decisions**, not self-signedness itself. Clients need proper trust anchors and path validation.

### "Having a .crt file means you have the private key"

Not by default. Certificates usually hold public keys. Conversely, PEM/P12 files can embed private keys—protect and inspect them before sharing.

### "TLS encryption replaces application authorization"

No. TLS protects/authenticates channels within its model; it does not restrict which user or service may view which class's grades.

### "If a client gets a TLS error, turn off verification to keep uptime"

Dangerous anti-pattern: destroys peer authentication. Fix the chain, SAN, trust store, key/cert, CA rollover, or client config properly.

### "CA manager says Renewed so the endpoint is safe"

Insufficient. Verify runtime probes, reloads, all instances/regions, client trust, and deployment mappings.

### "Renewing a certificate equals rotating the key"

Not always. A new cert may reuse the same key; prove key rotation via key generation/swap events and key custody.

### "Revoking at the CA immediately stops all clients trusting it"

Not automatically. Clients vary in CRL/OCSP/status/fail modes, and some architectures rely on short-lived certs or trust updates. Test real behavior.

### "Short-lived certificates solve everything"

Not if automation fails, issuers are abused, service identities are wrong, or runtimes fail to reload.

### "Using mTLS means no authz needed"

No. An authenticated peer can still lack business permissions for an endpoint, tenant, or object.

### "Kubernetes Secrets protect all private keys by themselves"

No. Inspect RBAC, encryption, access logs, pod/namespace boundaries, deployment privileges, and secret lifecycles.

### "One wildcard certificate across all services is always simple and safe"

Incorrect generalization. Weigh name scope, key sharing, blast radius, secret distribution, and rotation impact.

### "Certificate Transparency proves the endpoint uses that certificate"

CT monitors publicly logged certificates; it does not prove deployment, key custody, TLS validation, or private PKI inventories.

### "A passing OpenSSL verify proves Java clients will always connect"

No. Trust stores, algorithms, hostname checks, TLS policies, and JDK/client populations can differ. Verify actual application runtimes.

### "A code-signing certificate proves the app is vulnerability-free"

No. Signatures help verify signed content and signer identity per policy. Build provenance, secure SDLC, and application testing remain required.

### "No alerts means no certificate issues"

Not if inventories/probes/alert routing broke. Verify monitoring health.

### "Missing evidence means the certificate is definitely broken"

Missing evidence is **uncertainty**, not automatic proof of failure—yet provides zero basis to conclude pass.

### "Risk acceptance turns Fail into Pass"

Acceptance is a bounded governance decision, not a change to test outcomes or mandatory obligations.

### "Certificates only need review near expiration"

Certificates/CAs/keys/trust can change via service deploys, DNS, identities, vendors, incidents, policies, or algorithms. Maintain **change-driven reassessment**.

## 32. Practical Exercises

### Exercise A — Distinguishing Certificates, Keys, and Trust

A Java backend must call a partner's HTTPS API. An operator sees a certificate verification error and proposes importing the server's entire certificate plus private key into the Java truststore.

Explain:

1. What role does a trust store play; does a client need the server's public certificates or private key?
2. Which SANs, chains, trust anchors, and client runtimes must be verified?
3. Why is placing a partner's private key in a trust store inappropriate?
4. What risks emerge if replaced with an always-accept `TrustManager`?
5. What evidence confirms post-fix that the client trusts only the exact identity?
6. What still needs checking in application authorization?

**Hint:** Clients verify public certificates/trust chains; server private keys are never materials to distribute to clients.

### Exercise B — Renewal Does Not Equal Served Certificate

A cloud certificate manager reports a new certificate issued with 90 days remaining. Yet some mobile app learners receive TLS errors.

Build an investigation plan covering:

- Endpoints/SNI, regions, proxies, load balancers, and runtime instances.
- Served fingerprints/serials, chains, hostnames, and validity.
- Deployment/secret references and reload histories.
- Trust store differences across mobile/JVM/browser clients.
- Safe containment/rollback options.
- Criteria to mark renewal complete.
- Additional monitoring to avoid false-greens.

**Hint:** CA dashboards and served certificates can diverge; collect evidence along each affected path.

### Exercise C — mTLS Does Not Replace Authorization

Learning API allows `report-worker` to export data solely for assigned classes. The worker holds a valid mTLS certificate yet due to a policy flaw can export all tenants.

Distinguish:

1. What mTLS already proved.
2. What authorization has not proven.
3. How service identity is extracted from SAN/namespace/issuer under the model.
4. Tests for a wrong-CA client cert, right-CA wrong-identity client cert, and valid client unauthorized for another tenant.
5. Evidence required from TLS, app audits, jobs/files, and deployments.
6. How the risk owner should receive the report.

### Exercise D — Designing an Issuance Policy

An organization uses a private CA for production. Team A holds an automation token and requests a certificate bearing Team B's service name.

Write security requirements for:

- Requester authentication and identity ownership validation.
- Namespace/service account entitlements.
- CSR/public key checks and SAN/EKU constraints.
- Approvals, auditing, and key custody.
- Negative tests for unauthorized SANs.
- Reissuance/revocation and incident response.
- Periodic evidence reviews.

**Hint:** A CA signing with proper algorithms can still issue **the wrong identity** if authorization workflows fail.

### Exercise E — Compromised Private Key

A PKCS#12 file holding a production server private key appears in an overly readable artifact repository.

Write an incident response plan:

1. Scope affected services, cert serials, key reuse, and potential readers.
2. Preserve evidence without re-exposing the private key.
3. Containment, rekey/reissue, deployment/reload, and safe rollback.
4. Client revocation behavior and compensating measures.
5. Hunting for impersonation or abuse indicators, stating uncertainties.
6. Retesting client trust and application behavior.
7. Impact assessment, approvals, and communications per authority.
8. Updating key custody, pipelines, and alert rules.

**Hint:** Never renew with the compromised key. Never assert zero abuse solely from absent alerts.

### Exercise F — CA Rollover for Legacy JVMs

An internal CA must rotate its intermediate/root per schedule while the estate runs Java services on diverse JDK versions plus an infrequently updated device client.

Sequence the rollout:

- Inventory clients, trust stores, and certificate dependencies.
- Plan trust-anchor distribution ahead of leaf cutover.
- Test chains/names/EKUs across client cohorts.
- Mechanisms to keep dual trust during overlap and retirement timing.
- Rollback and handling incompatible clients.
- Evidence for trust-store versions, runtime handshakes, and remediation.
- Go/no-go criteria and legacy device residual risk.

### Exercise G — Reading a Certificate Is Not Assurance

An assessor receives a screenshot of a certificate file with the right SAN, three months before `Not After`, from an approved CA. The service owner asks to conclude all API traffic was properly authenticated all quarter.

Identify:

- Which claim is actually supported?
- Which evidence is missing across runtime, clients, trust stores, private keys, and period?
- Which TLS termination paths need inventorying?
- Are wrong-hostname/chain tests and revocation checks needed per policy?
- Absent evidence on an older mobile SDK, how should the conclusion be phrased?

### Exercise H — Building a Control Register and Metrics

A platform has 200 TLS endpoints, 10% internal mTLS, some certs from external CAs, and 15 endpoints lacking clear owners. Certificate manager tracks only certs it issued.

Produce:

1. An inventory data model with owners, SANs, issuers, serials, expiries, key references, and runtime locations.
2. A discovery and reconciliation plan across CAs, ingress, JVMs, meshes, and service registries.
3. Risk-based prioritization for ownerless endpoints.
4. At least five controls with test methods and evidence.
5. Metrics avoiding equating "CA managed" with "runtime trusted."
6. Findings and exception workflows for legacy certs.
7. Automation/monitoring roadmap by criticality.

### Exercise I — Code Signing and Release Chains

A pipeline builds a Java JAR, signs it with a key in the signing system, and deploys to production. Security holds only a record stating "signature valid."

Analyze:

- What does a valid signature prove?
- How to reconcile signer identity, key custody, commit, build, artifact digest, and deployment?
- If the signing key leaks, does the system know which artifacts need review?
- Under which policy are revocation/cert expiry and historical signatures checked?
- Which controls stop an invalid artifact from being signed by a valid key?

### Exercise J — Assurance Report with Failures and Evidence Gaps

A hypothetical review period records:

- Inventory lists 80 public endpoints; discovery finds 6 unknown endpoints.
- 70 CA-manager certificates auto-renewed recently.
- 2 production ingresses still serve old certs, one already expired.
- 15 internal mTLS services lack negative trust/authorization tests.
- One Java client group disabled hostname verification to bypass trust errors.
- CT monitor spotted a new certificate for an ownerless subdomain.
- No logs exist proving private CA key custody was reviewed during the period.

Write the report addressing:

1. Which items are **control failures**, **inventory gaps**, and **insufficient evidence**?
2. Risk scenarios, impact, and remediation priorities by business criticality.
3. What requires immediate containment and who owns it?
4. Tests/evidence needed to close each finding?
5. Can "100% certificate compliant" be concluded?
6. How to report scope, period, assumptions, and residual risk to the CISO.
7. Which triggers to add to prevent recurrence?

**Hint:** Expired runtime cert and disabled hostname verification are observed failures; missing mTLS tests and CA custody logs are evidence gaps. The CT certificate needs investigation before confirming unauthorized issuance.

## 33. Evidence-Based Certificate Management Checklist

The checklist below aids program reviews; **checking every box does not automatically prove all certificates/controls pass**.

- [ ] Inventory covers in-scope public/internal TLS, mTLS, device, CA, and signing certificates.
- [ ] Critical endpoints/identities have clear service, technical, and risk owners.
- [ ] Inventory tracks SANs, issuers/serials/fingerprints, validity, purposes, endpoints, and deployment refs.
- [ ] Zero private keys or passwords stored in inventories/evidence.
- [ ] CAs/profiles, identity vetting, and issuance authorization are approved.
- [ ] CSRs/public keys are not treated as proof of domain/identity ownership.
- [ ] Private keys have custody controls, RBAC, rotation, and incident plans aligned to risk.
- [ ] Trust stores, keystores, CA certs, leaf certs, and key material are clearly distinguished.
- [ ] TLS clients enforce chain, hostname/identity, purpose, and policy checks.
- [ ] No trust-all or disabled hostname verification outside isolated, controlled exceptions.
- [ ] mTLS peer identities map accurately to workloads and application authorization.
- [ ] Bypass/plaintext paths checked where architecture requires mTLS.
- [ ] Certificate renew/reissue and key rotation distinguished clearly in records.
- [ ] Runtime served certificates reconciled against CA issuance/deployments, not just dashboards.
- [ ] Pre-expiry alerts, health checks, and owner escalations exist by criticality.
- [ ] Renewal controllers, DNS/ACME credentials, and issuer scopes are protected.
- [ ] Revocation/status/fail behaviors understood and tested in required clients.
- [ ] CA/trust rollovers have compatibility plans, reviews, and rollbacks.
- [ ] Certificate Transparency/issuance anomaly monitoring applied where fitting.
- [ ] Retired services/devices undergo cert/key/trust/authorization cleanup.
- [ ] Code-signing certificates and verifiers governed if in scope.
- [ ] Test matrix covers positive/negative, key mismatch, expiry, chain, identity, and mTLS.
- [ ] Evidence matches actual clients/JDKs/proxies, environments, deployments/builds, and periods.
- [ ] Evidence maintains provenance, completeness, reliability, integrity, and limitations.
- [ ] Design, implementation, and operating effectiveness distinguished.
- [ ] Assessments clearly record Pass, Fail, Insufficient evidence, N/A, and exceptions per policy.
- [ ] Findings carry impact, owner, deadline, fix, retest, and residual risk decisions.
- [ ] Risk acceptance never turns Fail into Pass or waives mandatory obligations.
- [ ] Reassessment triggers exist for CA, SAN, client, vendor, key, trust, cert, or app policy changes.
- [ ] Executive reporting states **what was proven, what remains unproven, and what risks persist**.

## 34. Key Takeaways

- **Certificate management governs the certificate and trust lifecycle**, from identity verification, key generation/protection, issuance, and deployment through renewal, revocation, retirement, and assurance.
- **Certificates bind public keys to identities via issuer signatures/policies; private keys require protection.** A CSR does not prove identity ownership.
- **Chain trust, SAN/hostname, validity, KU/EKU, algorithms, trust anchors, and client behavior** all matter; checking `Not After` alone fails.
- **CA issued does not equal deployed, deployed does not equal loaded/served, and served does not equal client trusted.** Evidence is required for every link.
- **Renewal differs from key rotation**; upon key compromise, execute rekey/reissue, trust updates, revocation, and abuse investigations.
- **mTLS authenticates peers yet never replaces application authorization** over functions, tenants, or data.
- Trust stores/CA roots are **major security decisions**, while disabling hostname verification or using trust-all are critical anti-patterns.
- ACME, short-lived certificates, HSMs, and managed CAs aid automation/custody yet **do not eliminate identity, authorization, and operational risks**.
- Revocation must be evaluated via **actual client behavior**, not merely a Revoked badge in a CA dashboard.
- Security assurance requires **risk → requirements/controls → tests/evidence → claims/assessments → findings/remediation → residual risk**, with explicit scope, timeframe, and limitations.
- Mature programs sustain **inventory reconciliation, runtime verification, alerting, key/CA lifecycle governance, incident response, and continuous reassessment** across development and operations.
