# Renewing and Replacing Certificates Before Expiration in Network PKI

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **time-valid certificate**, a **policy-compliant certificate**, the **certificate actively served by a server**, and a **newly issued but undeployed certificate**.
2. Explain **`notBefore`**, **`notAfter`**, remaining lifetime, trust chains, SAN, EKU, revocation status, and why waiting until expiration day easily causes outages.
3. Distinguish **renewal, reissuance, rekey, certificate replacement, CA/intermediate rotation, and trust-anchor rotation**, along with when key rotation or extended transition windows are mandatory.
4. Calculate a **renewal window** from certificate lifetime, issuance lead time, deployment, testing, rollback, and incident buffers rather than applying one fixed threshold everywhere.
5. Build an automated pipeline: **inventory → approaching-expiry detection → certificate request → validation → staging → canary/rolling rollout → verification → completion/rollback**.
6. Apply principles across **TLS web/reverse proxies, mTLS service-to-service, VPNs, Wi-Fi 802.1X/EAP-TLS, RADIUS, network appliances, cloud load balancers, and Kubernetes**.
7. Design monitoring, runbooks, and tests using **OpenSSL, keytool, telemetry, and offline scheduling labs** without exposing private keys or acting outside authorized scope.

## 1. Why Renew Certificates Before Expiration?

An HTTPS website can run smoothly for months and then suddenly stop serving users when its **server certificate expires**. Properly verifying browsers or TLS clients reject certificates outside their validity window. Similar outages occur in:

- VPN concentrators or ZTNA portals using server certificates.
- Enterprise Wi-Fi using **EAP-TLS**, RADIUS server certificates, or client device certificates.
- mTLS between microservices, API gateways, service meshes, or VPN-backed connections.
- Load balancers, ingress controllers, reverse proxies, WAFs, and edge CDNs.
- Management APIs on switches/routers/firewalls, controllers, BMCs, and monitoring tools.
- Partner integrations relying on certificate pinning or custom CAs/truststores.

Certificate expiration causes **loss of availability**, while rushed fixes like disabling certificate verification threaten **authentication and channel security**.

Within `SECURITY_NETWORK_SECURITY`, this lesson belongs to **PKI and Certificates for Networks**. Content connects directly to TLS, firewalls, VPNs, NAC/802.1X, cloud networking, IDS/IPS, threat modeling, and secure network operations.

> **Principle:** Certificate rotation succeeds only when the **right certificate, right identity, right trust chain, and matching key are deployed across every serving point, verified cleanly by actual clients, services stay healthy, and old credentials have a retirement plan**.

### 1.1. A Valid File on Disk Is Not Necessarily What Clients Receive

For instance, operations places `new-cert.pem` on a reverse proxy yet forgets to reload the process, or updates only one of three load balancers. Consequently:

- `new-cert.pem` on disk shows plenty of remaining lifetime.
- A worker still serves the expiring `old-cert.pem`.
- Clients hitting region A succeed while region B fails.
- Clients reusing old TLS sessions or resumption may skip full handshakes and miss the new cert briefly.
- Backend mTLS may use a completely different certificate from the public edge.

Distinguish **certificate issued**, **certificate installed**, **certificate loaded**, **certificate served**, and **certificate verified by intended clients**.

### 1.2. Renewal Is Not Purely Administrative

Renewal must preserve all of these simultaneously:

1. **Confidentiality:** private keys never leak; approved TLS algorithms/modes remain enforced.
2. **Integrity:** configurations and certificate chains cannot be altered without authorization.
3. **Authenticity:** certificate SAN, issuer, EKU, and trust chain match the intended purpose.
4. **Availability:** no downtime during swap; every endpoint/region functions.
5. **Auditability:** clear owner, ticket, issuance logs, configuration versions, and acceptance evidence.

## 2. PKI Structure to Understand Before Replacing Certificates

A PKI typically includes:

- **Trust anchor/root CA:** root trusted by clients or policy; distributed to truststores.
- **Intermediate/issuing CA:** intermediate CA signed by the root or another CA, usually issuing leaf certificates directly.
- **Leaf/end-entity certificate:** certificate of an HTTPS server, VPN gateway, device, or service client.
- **Private key:** secret matching the certificate's public key; protected separately.
- **Certificate chain:** set of certificates enabling clients to build a trust path from leaf to trust anchor.
- **CSR (Certificate Signing Request):** signing request carrying the public key and proposed identity fields; the CA determines final certificate content per validation workflow.
- **CRL/OCSP or other status mechanisms:** identifies revoked certificates when systems check status.

```mermaid
flowchart TD
    R["Root CA\ntrust anchor"] --> I["Issuing CA\nintermediate"]
    I --> L1["Leaf: api.lab.example.test"]
    I --> L2["Leaf: VPN gateway"]
    I --> L3["Leaf: managed device"]
    L1 -. "TLS handshake" .-> C["HTTPS client"]
    L2 -. "TLS/IKE verification" .-> C2["Remote access client"]
    L3 -. "mTLS / EAP-TLS" .-> C3["Server / RADIUS"]
    C -. "Truststore" .-> R
    C2 -. "Truststore / policy" .-> R
    C3 -. "Truststore / policy" .-> R
```

Simplified diagram: CAs may span multiple tiers or cross-signing, clients do not necessarily need the server to send the root, and truststores vary across browsers, OSes, Java, network appliances, and applications.

### 2.1. Core X.509 Fields

| Field/Concept | Meaning | Risk During Certificate Replacement |
|---|---|---|
| `notBefore` | Start of validity window | New certificate not yet valid due to time/clock skew |
| `notAfter` | End of validity window | Handshake validation fails once past expiration |
| **Subject / SAN** | Identity associated with cert; SAN used for name/IP checks | Missing required FQDN, IP, or alias |
| **Issuer / AKI / SKI** | Information linking certificates along the chain | Wrong issuing CA or trust path |
| **Key Usage / Extended Key Usage** | Permitted key/certificate uses | Server cert mistakenly issued for disallowed client auth |
| **Basic Constraints** | Distinguishes CA from end-entity and chain depth limits | Invalid chain structure or signing authority |
| **Serial number** | CA-scoped certificate identifier | Confusing old vs. new cert sharing the same SAN |
| **Public key / algorithm** | Public key and cryptographic algorithm | Backend/client incompatibility after key-type change |
| **Certificate policy / name constraints** | PKI policy restrictions where enforced | Clients or gateways reject the new certificate |
| **AIA/CDP/OCSP info** | Hints for fetching intermediates/revocation status | Unreachable endpoints or incomplete chain |
| **Certificate fingerprint** | Hash uniquely identifying a specific certificate | Mistaking certificates sharing Subject yet differing in serial |

**Expiration via `notAfter` is only one validation check.** An unexpired certificate can still be rejected for wrong SAN, untrusted CA, wrong key usage/EKU, deprecated signature algorithm, revocation, missing intermediate, or client policy.

### 2.2. Clocks and Timezones

X.509 validity uses absolute timestamps; standardize on **UTC** in operations and verify time sync on both servers and clients.

Example:

```text
notBefore = 2027-01-01T00:00:00Z
notAfter  = 2027-04-01T00:00:00Z
```

When planning, never compare date strings in local user timezones alone. A client with significant clock skew may report **certificate not yet valid** or **certificate expired** while monitoring elsewhere sees green.

## 3. Renewal, Reissue, Rekey, and Rotation Are Not the Same

| Term | What Changes? | Typical Use Case |
|---|---|---|
| **Renewal** | New certificate issued to continue an approved identity/service with fresh validity | Certificate nearing scheduled expiration |
| **Reissuance** | CA reissues certificate, often same name and purpose | Fixing data errors, policy, SAN, org, or issuing chain |
| **Rekey** | Generate a **new key pair** and issue a new certificate for the new public key | Policy-mandated rotation, suspected key compromise, stronger algorithm |
| **Leaf rotation** | Transition serving endpoints from old leaf to new leaf | Pre-expiry HTTPS/VPN/mTLS rollout |
| **Intermediate CA rotation** | Replace issuing CA/issuing chain | Issuing CA key rotation, expiry, PKI migration |
| **Root/trust-anchor rotation** | Replace root trusted by clients | PKI overhaul, CA expiry/compromise, policy change |
| **Revocation** | CA declares certificate untrusted prior to expiry for cause | Key compromise, misissuance, lost asset, privilege change |
| **Replacement** | Broad operational term: swap running credential/certificate for another | Routine maintenance or incident response |

**A product's “renew” button might reuse the private key or generate a new one.** Never infer from a UI label that the key rotated; inspect policy, issuance workflow, and public-key fingerprint.

### 3.1. Reuse or Replace the Private Key?

**Key reuse** simplifies rollout in some systems, yet if the old key was exposed, a new certificate with the same key **does not fix the compromise**.

**Generating a new key** suits proactive security lifecycles and is mandatory upon private-key risk. However, prepare:

- HSM/TPM/PKCS#11/KMS or keystore support for the new key.
- Ensuring the new certificate carries the **matching public key**.
- Updating and verifying every component accessing the new private key.
- Keeping the old private key intact until rollback window closes—unless key-compromise response mandates immediate destruction.
- Updating pins/trust beforehand if clients pin the public key/cert.

In a key compromise, **security overrides rolling back to the old key**; replace and revoke rather than reverting to a compromised credential.

## 4. Certificate Types Requiring Dedicated Schedules

| Type | Who Presents? | Who Verifies? | Common Impact on Expiration |
|---|---|---|---|
| **Public HTTPS server** | Reverse proxy/CDN/web server | Browsers/API clients | Website/API outage |
| **Private TLS server** | Internal service, ingress, DB proxy | Service clients, apps, Java truststores | Internal connectivity outage |
| **VPN server/gateway** | VPN/remote access endpoint | VPN clients | Users unable to establish tunnels |
| **mTLS client** | Workload/device | Server/PEP | API or service-to-service rejections |
| **mTLS server** | Internal service | Workload clients | Sidecars/connectors log TLS errors |
| **EAP-TLS RADIUS server** | AAA/RADIUS | Wi-Fi/802.1X supplicants | Endpoints fail network authentication |
| **EAP-TLS device cert** | PKI-enrolled laptop/phone/IoT | RADIUS/NAC | Devices denied network authorization |
| **Network device admin UI** | Switch/router/firewall/AP | Admin clients, automation | HTTPS/API management broken or untrusted |
| **Monitoring/agent identity** | Collector, agent, or server | Monitoring peers | Lost logs/metrics or control-plane outage |
| **IoT/OT certificate** | Device/controller | Policy peers | Disconnected devices, difficult physical updates |
| **Trust anchor/issuing CA** | CA chain/truststore | All relying parties | Broad multi-service outages |

You cannot apply identical calendars to **90-day** web certificates and **multi-month/year** certificates on devices lacking automation. For short-lived certificates, set renewal timing by **percentage of lifetime and operational SLA**, rather than waiting for a “30 days left” alert on a cert that lives only a few days.

## 5. Inventory: Know Which Certificates Exist and Who Owns Them

To avoid expiration surprises, maintain an **inventory linked to services and enforcement points**.

### 5.1. Suggested Schema

| Data Group | Fields to Store |
|---|---|
| **Certificate identity** | Certificate ID, serial, SHA-256 fingerprint, issuer, key algorithm |
| **Service identity** | FQDN/IP SAN, EKU, owner, application, business criticality |
| **Timestamps** | `notBefore`, `notAfter`, `issued_at`, `first_seen`, `last_verified`, renewal target |
| **Trust chain** | Intermediate, root/trust anchor, associated truststores, CA rotation dates |
| **Private key** | Key reference, HSM/KMS/vault/keystore ID, custodian; **never store raw private keys in inventory** |
| **Deployment locations** | Host/service, listener IP:port, SNI, load balancer, region, pod, device fleet |
| **Dependent clients** | Browsers, OSes, Java truststores, VPN clients, Wi-Fi supplicants, partner pinning |
| **Lifecycle** | CA/ACME account, automation owner, last renewal attempt, deployment state |
| **Change control** | Change ticket, rollout/rollback owner, policy version, approvals |
| **Evidence** | Observed handshake fingerprints from probes, logs, monitoring sources |
| **Permissions** | Who may request/revoke/deploy certs; secret-access audits |

**One certificate can sit on many nodes, and one node can serve many certificates by SNI.** Model inventory as **many-to-many** with historical tracking rather than “one host, one certificate.”

### 5.2. Discovering Certificates Across Sources

- **CA / ACME client logs:** reveals issued certificates.
- **Certificate stores** on hosts, Java keystores/PKCS#12, HSMs, vaults: reveals stored certificates.
- **Load balancer/CDN/Ingress/WAF inventories:** reveals edge listener configs.
- **TLS handshake observations** on authorized endpoints: reveals the certificate **actually presented to clients**.
- **MDM/NAC/VPN systems:** reveals network-access client/server certificates.
- **Certificate Transparency (CT) logs:** helpful for logged public Web PKI certs; **does not cover private PKI**.
- **CMDB/IPAM/IaC:** identifies assets/owners and service dependencies.

Never rely on one single tool. A CA-issued certificate not yet deployed, and a file on disk never loaded by the running process, are distinct failure modes.

### 5.3. Unowned Assets Are an Operational Vulnerability

Certificates lacking clear owners are prone to missed renewals, especially on legacy gear or vendor-run services. Maintain:

- Primary and backup owners.
- Vendor or CA contracts/SLAs.
- Runbooks and authorized personnel with system access to swap certificates.
- Alert channels independent of individuals on vacation.
- Complete lists of serving points, including DR, standby nodes, IPv6, secondary regions, and staging/production.

## 6. Calculating the Pre-Expiry Renewal Window

### 6.1. Input Variables

Notation:

```text
T_expire    = notAfter timestamp of current certificate
T_issue_p95 = P95 issuance duration from CA/ACME
T_deploy_p95= deployment duration across all serving points
T_verify    = testing and client validation duration
T_rollback  = buffer reserved for safe rollback
T_buffer    = contingency for outages, CA rate limits, change freezes, holidays
T_policy    = minimum policy-mandated lead time by criticality

required_lead = T_issue_p95 + T_deploy_p95
                + T_verify + T_rollback + T_buffer

target_lead   = max(required_lead, T_policy)

target_start  = T_expire - target_lead
```

If `target_lead` **equals or exceeds the entire certificate lifetime**, a manual workflow is unsustainable. Shorten issuance/deployment times, increase automation, or adjust key management architecture.

This is a **scheduling model**, not a mandatory RFC rule. Durations and percentiles must come from real infrastructure and CA metrics.

### 6.2. Illustrative Example

Suppose:

- Today: **2026-11-28**, UTC operational window.
- Leaf TLS cert expires: **2027-02-26** (roughly 90 days out).
- CA issuance P95: 2 days.
- Multi-edge deployment: 2 days.
- Verification/app tests: 1 day.
- Rollback: 1 day.
- Buffer: 7 days.
- Policy requires starting at least 30 days ahead.

```text
required_lead = 2 + 2 + 1 + 1 + 7 = 13 days
target_lead   = max(13, 30) = 30 days
target_start  = 2027-02-26 - 30 days = 2027-01-27
```

**2027-01-27 is the latest allowed start date under the sample policy**, not a target date for pipelines to sit idle until. Well-run automation can renew earlier within CA/policy rules and system minimum thresholds.

### 6.3. Tiered Alerting

| Suggested Milestone for Suitable Lifetimes | Purpose | Action |
|---|---|---|
| Reach **`target_start`** | Trigger/scan renewal status | Create renewal job, assign owner |
| Exceed expected issue/deploy time | Catch stuck pipelines | Escalate to CA/secret/deployment owners |
| Remaining time < **estimated repair time** | Clear outage risk | Escalate to high-priority incident/change |
| Certificate expired | Active outage or immediate risk | Trigger incident, execute controlled recovery |
| New certificate serving everywhere | Confirm rollout | Close task, schedule old credential retirement |
| **Very short-lived** certificates | Never use absolute 30-day thresholds | Alert by lifetime percentage, automation health, consecutive failures |

Thresholds like 30/14/7 days are policy examples only. Tie alerts to **impact/risk** rather than equating low-priority lab devices with production RADIUS or VPN gateways.

## 7. Standard Renewal Workflow: Issuance Is Not Deployment

```mermaid
flowchart TD
    A["Inventory + owner + notAfter"] --> B["Renewal milestone / automation trigger"]
    B --> C["Prepare new key or key reference"]
    C --> D["Request CA / ACME / enterprise PKI"]
    D --> E{"Issued cleanly?"}
    E -- "No" --> F["Log error + bounded retry + escalate"]
    F --> D
    E -- "Yes" --> G["Verify SAN / EKU / chain / key match / time"]
    G --> H{"Offline checks pass?"}
    H -- "No" --> I["Reject artifact + fix issuance"]
    I --> D
    H -- "Yes" --> J["Staging + canary deployment"]
    J --> K["TLS/mTLS probes + app positive/negative tests"]
    K --> L{"Canary passes?"}
    L -- "No" --> M["Safe rollback + investigate"]
    L -- "Yes" --> N["Rolling update remaining nodes/regions"]
    N --> O["Verify served certificate + service health"]
    O --> P{"All targets pass?"}
    P -- "No" --> M
    P -- "Yes" --> Q["Update inventory + retire old credential"]
```

### 7.1. Preparation Phase

1. Confirm **FQDN, SNI, IP literal SAN if used, service owner, key usage/EKU, and client compatibility**.
2. Verify which CA has authority, **public vs. private PKI**, and validation method.
3. Confirm key policy: generate new key, HSM/TPM usage, or approved reason to reuse key.
4. Check maintenance windows, change freezes, and downstream system dependencies.
5. Confirm rollback steps, separating **deployment faults** from **key compromise**.

### 7.2. Artifact Validation Phase

Before installing on servers:

- Does the leaf have exact **SAN, EKU, algorithm, `notBefore`/`notAfter`**?
- Does the certificate's public key match the intended private key/key reference?
- Does the intermediate chain validate at **actual client truststores**?
- Do CA/certificate policies or pinning require special transition steps?
- Are PEM/PKCS#12/JKS files secured as secrets with zero key logging?
- Is the new certificate already effective (`notBefore` ≤ now) at deploy time?
- Do DNS/CDN/gateway routes point accurately and did all nodes receive the certificate?

### 7.3. Deployment Phase

- Upload/install artifacts via authenticated, audited channels.
- Use **staging and syntax validation** before changing live listeners.
- Canary one node or small traffic slice within controlled bounds.
- Once verified, perform a **rolling update** honoring health/capacity; never drop all edge capacity simultaneously.
- Test **IPv4/IPv6, SNI, TLS 1.2/1.3 (if supported), legacy clients, mTLS, and every hostname**.
- Verify **the certificate actually served on fresh connections** at every edge, not just disk timestamps.
- Update inventory/tracking, archive evidence, and schedule old credential deletion.

## 8. Automating Renewal with ACME and Enterprise PKI Protocols

### 8.1. What Is ACME?

**ACME (Automatic Certificate Management Environment)** per RFC 8555 lets clients automatically request and manage certificates with a CA after proving identifier control via CA-supported challenges.

An ACME pipeline typically executes:

1. ACME account and CA authorization.
2. Order for target names.
3. Authorization/challenge proving domain/identifier control.
4. CSR submission and issuance.
5. Fetching certificate chain.
6. Deployment via scoped hooks/controllers.
7. Verifying live serving and monitoring the next renewal cycle.

**Issuing the certificate alone** does not complete renewal: if the deployment hook fails, apps keep serving the expiring certificate.

### 8.2. Common Validation Challenges

| Challenge | Signal Checked by CA | Best Fit | Caveats |
|---|---|---|---|
| **HTTP-01** | Verification token served over HTTP on requested domain | Websites with suitable public HTTP challenge endpoints | CA must reach right DNS/HTTP route; no wildcard support |
| **DNS-01** | TXT record under `_acme-challenge` with proof token | Non-HTTP-exposed names, wildcards where CA supports | Scope DNS update rights; propagation, caching, cleanup |
| **TLS-ALPN-01** | Specialized TLS ALPN challenge response on TLS port | Compatible TLS services and supporting clients/CAs | Must route challenge cleanly at TLS edge; limited LB support |

**Wildcards in ACME normally require DNS-01** per ACME support; HTTP-01 cannot prove wildcard control. Restrict DNS TXT permissions strictly **by zone/record or scoped account**, since overly broad DNS API tokens enable unauthorized issuance.

### 8.3. Common Automation Failure Points

- ACME account key or DNS API credentials revoked or expired.
- DNS CAA records forbid the requested issuing CA.
- Challenge endpoint blocked by WAF/CDN, redirects, or routing.
- DNS-01 TXT record not yet propagated to authoritative servers queried by CA.
- CA rate limits or outages; aggressive retries worsen throttling.
- CSR/SAN template outdated after service renames.
- Certificate issued yet **deployment/reload/secret sync** failed.
- Automation plugin lacks permissions on HSM/KMS or file ACLs.
- CA rotated intermediates while custom client truststores lagged behind.
- Monitoring watches only old certificate expiry rather than **issuance pipeline health**.

**DNS CAA** (Certification Authority Authorization) restricts which CAs may issue for a domain in Web PKI; it does not replace protecting DNS/API accounts or prevent private key leaks and broken deployments.

### 8.4. EST, SCEP, and Device Issuance Protocols

Enterprise PKI often involves:

- **EST (Enrollment over Secure Transport):** certificate enrollment/renewal over a secured channel for supporting devices and clients.
- **SCEP (Simple Certificate Enrollment Protocol):** common in MDM and network/IoT devices; auth/key protection depends on server/client/policy.
- **MDM/UEM certificate payloads:** management platforms integrating CA/SCEP/PKCS#12 to issue, renew, and revoke credentials.
- **Service mesh/workload PKI:** identity controllers automatically issuing short-lived mTLS certificates.

Never assume an **EAP-TLS client certificate** or **VPN certificate** workflow mirrors a web server ACME flow. Verify protocol, key custody, trust anchors, and renewal mechanics for each device class.

## 9. Private Keys: The Most Critical Element of Replacement

### 9.1. Key Generation and Storage Policy

- Generate keypairs via approved libraries/hardware with proper entropy.
- Use **HSM, TPM, secure elements, or KMS** when required by threat model.
- Enforce least privilege on secret stores, processes, and automation accounts.
- Never commit private keys to Git, send via email/chat, or log to SIEM.
- When key distribution is unavoidable, use authenticated, encrypted, audited channels with minimal recipients.
- Never copy sensitive tenant private keys indiscriminately across unrelated systems.
- Perform backups and recovery strictly under controlled key-management procedures.

### 9.2. Certificate, CSR, and Private Key Differ

```text
Private key (secret)
  |
  +--> Public key
            |
            +--> CSR sent to CA
                       |
                       +--> CA signs leaf certificate
                                 |
                                 +--> Public certificate + chain
```

**Public certificates contain no private key.** CSRs can be created with fresh keys; the CA binds the certificate to the public key. An unexpired certificate whose private key is lost or mismatched cannot complete handshakes requiring key-possession proof.

### 9.3. When to Revoke Immediately Instead of Waiting for Schedule

Upon evidence of private key compromise, unauthorized access, or misissued identity:

1. Classify compromise per policy and CA rules.
2. Block/replace keys/certificates at usage points to stop misuse.
3. Request CA revocation of affected certificates per policy/regulations.
4. Terminate dependent sessions/tokens still posing risk.
5. Check CT logs, secrets/logs, account privileges, and key-spread scope.
6. Never retain a compromised key just for rollback convenience.
7. Monitor recovery across clients/endpoints.

**Routine renewal and key compromise response are fundamentally different playbooks**; step ordering and rollback rules must reflect risk.

## 10. Trust Chains, CA Rotation, and Client Compatibility

### 10.1. Leaf Swap vs. Intermediate/Root Swap

**Leaf rotation:** if issuer/trust chain stays unchanged, focus on SAN, key, validity, deployment, and client verification.

**Intermediate rotation:** the new leaf may chain to a different intermediate CA. Servers must supply the required chain, and clients must build a valid path.

**Root/trust-anchor rotation:** carries broader impact since clients must trust the new root. For internal systems **lacking auto-updating truststores**, devices may accept the old leaf yet reject the new leaf even while both are unexpired.

### 10.2. Principle: “Trust First, Certificate Second”

When rotating CAs where client truststores can be updated, a safe sequence is:

1. Inventory **all clients/truststores** communicating with the service.
2. Distribute new root/intermediate trust configuration per policy; verify trust status and effective time.
3. Maintain a **dual-trust overlap window** trusting old and new if risk/policy permits.
4. Roll out new server/client certificates via canary/rolling waves.
5. Verify legacy clients, offline devices, Java truststores, MDM, EAP-TLS/VPN.
6. Once dependencies clear and criteria are met, remove the old trust anchor/certificate per plan.

**Never apply “trust both” if the old CA or key was compromised and must be distrusted immediately**; in an incident, controlled disruption may be necessary to protect identity integrity.

### 10.3. Cross-Signing and Pinning

**Cross-signed intermediates** provide transitional trust paths, yet different clients can select different chains. Never assume a chain accepted by modern browsers works on embedded devices.

**Certificate/public-key pinning** can break valid rotations even when the CA chain passes. When pinning exists:

- Inventory pin owners across mobile apps and partner systems.
- Plan pin/backup-pin transitions per design.
- Roll out client updates ahead of server key changes where required.
- Never disable certificate validation to bypass pin mismatches.
- Prepare recovery paths for offline clients that missed updates.

## 11. Renewing Certificates on Reverse Proxies and Load Balancers

### 11.1. One FQDN Can Traverse Many Listeners

```text
                 DNS / Anycast / Global LB
                         |
               +---------+---------+
               |                   |
             Region A            Region B
              LB A1               LB B1
              LB A2               LB B2
               |                   |
          Reverse proxy        Reverse proxy
               |                   |
             Backend             Backend
```

Identify whether certificates live on:

- Cloud-managed HTTPS load balancers/CDNs vs. self-managed servers.
- Nginx/HAProxy/Envoy/Apache vs. backend applications.
- SNI-specific vhosts vs. default listeners.
- IPv4, IPv6, TCP/443, and UDP/443/HTTP/3 if enabled.
- Gateways in primary and DR sites.
- Client-facing TLS vs. upstream TLS, which may use **two distinct certificates**.

### 11.2. Zero-Downtime Rollout

1. Issue new certificate/key and validate offline.
2. Stage into edge secret stores/certificate slots per procedure.
3. Canary on one LB node or deployment slice; verify fresh handshakes and app tests.
4. Shift traffic only when healthy, preserving capacity to prevent overload outages.
5. Execute **graceful** reload/restart per product capabilities.
6. Verify served fingerprint/expiry per IP:port/SNI across multiple vantage points.
7. Monitor handshake errors, latency, 5xx, and TLS session resumption/renegotiation per protocol.
8. Once all nodes stabilize, retire old certificates per retention policy.

**Never assume reloads are automatically zero-downtime:** behavior depends on software, version, TLS session handling, socket reuse, and health checks.

### 11.3. Checking the Right SNI

If `app-a.lab.example.test` and `app-b.lab.example.test` share IP:443, check the certificate served for **each SNI**, not just the default:

```bash
# Run strictly against loopback / authorized lab service.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app-a.lab.example.test \
  -verify_hostname app-a.lab.example.test \
  -CAfile ./lab-ca.pem \
  -verify_return_error \
  -showcerts < /dev/null
```

Check **Subject Alternative Name, issuer, serial, `notAfter`, and trust chain**. Never declare success solely because the file timestamp on disk updated.

## 12. Renewing Certificates on VPNs and 802.1X Wi-Fi Networks

### 12.1. VPN Servers/Gateways

A VPN client often validates the server certificate before prompting for user credentials or opening a tunnel. On rotation:

- Verify hostname/subject identity matches the VPN profile.
- Confirm clients trust the new CA/chain.
- Confirm servers/clients support the new key algorithm and EKU rules.
- Confirm HA/standby gateways receive matching certificates.
- Check whether IKEv2/IPsec, TLS VPN, or vendor appliances use distinct stores/files.
- Confirm long-offline remote endpoints receive trust updates prior to cutover.
- Check whether existing and new client sessions behave differently post-rotation.

Never disable certificate checks on VPN clients to cut helpdesk tickets. When chains change, stage **MDM/profile rollouts and recovery channels** ahead of cutover.

### 12.2. RADIUS/EAP-TLS Server Certificates

In enterprise Wi-Fi, **supplicants** authenticate the RADIUS/authentication server via TLS certificates per the configured EAP profile.

A botched rollover can **disconnect an entire office from Wi-Fi** even while APs and routers are healthy.

- Inventory **RADIUS/AAA nodes**, standby sites, and client-checked identities.
- Push any new issuing CA/subject names via MDM/supplicant profiles beforehand.
- Use an **EAP server certificate** with compliant policy/EKU and verified key binding.
- Canary via a dedicated test client/SSID/VLAN or authorized AAA test flow.
- Test across Windows/macOS/iOS/Android/IoT and distributed profiles.
- Verify AAA failover nodes serve consistent certificates/chains.
- Test fresh reconnect/reauthentication, not merely idle persistent Wi-Fi sessions.

### 12.3. EAP-TLS Client/Device Certificates

When **client certificates** near expiration:

- MDM/UEM must issue replacement certificates **before** old ones expire.
- Devices need reachable paths to enrollment/CA within policy, even before full corporate Wi-Fi access.
- Update device identity/trust mappings on NAC/RADIUS.
- When two certs coexist temporarily, supplicants must select **the right cert by issuer/EKU/SAN/policy** rather than picking the stale cert.
- Check revocation status for lost devices or offboarded employees and active sessions.
- Provide secure onboarding/support channels to re-enroll offline devices.

**Catch-22 trap:** a device needs corporate Wi-Fi to fetch a new cert, yet needs an unexpired cert to join Wi-Fi. Design **early renewal and protected bootstrap/remediation paths**.

## 13. Internal mTLS: Rotating Server and Client Independently

mTLS uses certificates in both directions:

```mermaid
sequenceDiagram
    participant C as Service client
    participant G as Service gateway / server
    participant P as PKI / identity controller
    P-->>C: New client cert + key reference
    P-->>G: New server cert + key reference
    C->>G: TLS handshake / server name verification
    G-->>C: Server certificate chain
    C->>G: Client certificate / proof of possession
    Note over C,G: Both validate chain, identity, EKU, policy
    C->>G: Authorized application request
```

In service meshes or internal microservices, note:

- **Client certs and server certs have separate lifecycles.**
- Workload identities may reside in DNS SANs or URI SANs per PKI/profile rather than CN.
- Sidecars/agents typically need **hot reload** of certs/secrets; verify actual product behavior.
- If trust anchors rotate, distribute trust bundles before issuing certificates under the new CA in normal transitions.
- Check service identity and authorization policies, not just `TLS handshake success`.
- If one side fails renewal, services partition even while the peer's leaf remains valid.

**Short-lived certificates** shrink exposure windows for compromised credentials, yet require **reliable automation, accurate clocks, outage contingencies, and telemetry**.

## 14. Java Keystores, Truststores, and Certificate Rotation

Java applications may use **PKCS#12, JKS**, JSSE settings, or native TLS libraries. Never assume Java inherits the OS truststore automatically.

### 14.1. What to Inventory

- `javax.net.ssl.keyStore` and `javax.net.ssl.keyStoreType` if system properties are used.
- `javax.net.ssl.trustStore` and truststore type.
- Framework, web server (Tomcat/Jetty/Netty), or driver TLS configs.
- Alias/key entries and attached certificate chains.
- Container image/volume/secret mounts and reload hooks.
- Separate CA bundles used by TLS clients to databases, message brokers, or external APIs.
- Expiration and trust across **both server and client certificates** when using mTLS.

### 14.2. Read-Only Lab Inspection Commands

```bash
# List entries in a lab PKCS#12 keystore; tool may prompt
# interactively for password. NEVER place passwords in scripts/logs.
keytool -list -v \
  -keystore ./lab-server.p12 \
  -storetype PKCS12

# List lab truststore to verify trusted CAs.
keytool -list -v \
  -keystore ./lab-truststore.p12 \
  -storetype PKCS12
```

**Never assume replacing a PKCS#12 file on disk reloads a running JVM.** Frameworks may need explicit hot-reload support or rolling restarts, and existing TLS connection pools can linger. Acceptance must test **fresh connections** and application health.

### 14.3. Safe Migration Path

1. Verify keystore aliases, certificate chains, and matching private keys.
2. Stage updated keystores/truststores via audited secret management.
3. On CA rotation, add the new trust anchor to Java clients prior to server cutover where suitable.
4. Canary one application instance; verify fresh TLS connections to dependencies.
5. Test **hostname verification**; never enable trust-all or permissive hostname verifiers.
6. Perform rolling deploy/restart while watching pool/handshake errors, traffic, and app metrics.
7. Audit other Java services still holding old truststores.
8. Retire old credentials and clean up secrets per policy.

## 15. Cloud, Kubernetes, and Certificate Controllers

### 15.1. Cloud/CDN Managed Certificates

Cloud providers may auto-renew **managed certificates**, yet the organization still owns key responsibilities:

- Maintaining valid **domain validation/DNS CAA** and domain ownership.
- Confirming managed certs attach to the right **listeners/regions/edge hostnames**.
- Checking certificate types and limits; never assume private CA or imported third-party certs auto-renew.
- Monitoring **pending validation, failed issuance, and failed deployment**.
- Managing separate origin/backend certificates if the CDN/LB terminates TLS and re-encrypts upstream.
- Checking backup endpoints, private endpoints, legacy ingresses, and DR regions.
- Controlling IAM privileges to issue/delete certificates and auditing changes.

**“Cloud-managed” does not mean “never expires.”** DNS ownership, validation, and attachment integrations can still break.

### 15.2. Kubernetes `cert-manager`: Declarative Example

An **intentionally minimal** example for a lab cluster with `cert-manager` and an issuer configured:

```yaml
# LAB EXAMPLE: will not work without matching issuer, DNS, and
# solver for the cluster and hostnames.
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: api-lab
  namespace: lab
spec:
  secretName: api-lab-tls
  dnsNames:
    - api.lab.example.test
  issuerRef:
    name: lab-issuer
    kind: Issuer
  duration: 2160h     # Example 90-day request; CA may enforce its own limits.
  renewBefore: 360h   # Example start renewal 15 days before expiry.
```

Notes:

- `duration`/`renewBefore` express resource intent; CAs can cap lifetimes and controller rules apply.
- A `Secret` can update while **Ingress controllers, gateways, or apps fail to reload**.
- Never copy one Secret carelessly across unrelated namespaces/tenants.
- Protect ACME challenge solvers, DNS-01 credentials, RBAC, and approval policies.
- Root/intermediate rotations require updating **client/workload trust bundles**, not just server Secrets.

### 15.3. Read-Only Lab Status Inspection

```bash
# Run only in lab or authorized clusters.
kubectl get certificate -n lab
kubectl describe certificate api-lab -n lab
kubectl get certificaterequest -n lab

# Inspect app resources (avoid printing raw TLS Secret/private key).
kubectl get ingress -n lab
```

These commands do not prove the gateway loaded the certificate; verify via **client TLS handshakes** over the real endpoint, SNI, and IP family.

## 16. Pre-Rollout Certificate Verification

### 16.1. OpenSSL Commands to Inspect a Leaf Certificate

```bash
# Read-only inspection of a public lab certificate file.
openssl x509 -in ./new-leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

# Inspect extensions: SAN, EKU, Key Usage, issuer...
openssl x509 -in ./new-leaf.pem -noout -text
```

Verify:

- SAN covers **exact FQDNs/SNIs or IP addresses** clients use.
- Certificate carries **`serverAuth`/`clientAuth`** where required by model/chain.
- RSA/ECDSA/EdDSA and algorithms are policy-compliant and client-supported.
- `notBefore` is already valid at deployment time.
- Issuer/trust chain fits client truststores.
- Leaf public key matches the intended private key without exporting keys from vaults/HSMs just to inspect.

### 16.2. Checking Minimum Remaining Time with OpenSSL

```bash
# Exits 0 if certificate remains time-valid
# after 30 days (2,592,000 seconds) from check time.
openssl x509 -in ./new-leaf.pem -noout -checkend 2592000
```

**`-checkend` checks only remaining validity time**; it ignores SAN, chain, key usage, revocation, policy, and what servers actually serve. Combine it with separate checks.

### 16.3. Verifying Chain and Hostname

```bash
# Authorized lab Root CA and intermediate chain.
openssl verify \
  -CAfile ./lab-root-ca.pem \
  -untrusted ./lab-intermediates.pem \
  -purpose sslserver \
  -verify_hostname api.lab.example.test \
  ./new-leaf.pem
```

This tests a single trust path under OpenSSL and the given files. **Real clients may have different truststores/policies**, so `OK` in the lab does not guarantee acceptance on Android, Java, embedded devices, or partner systems.

### 16.4. Checking the Certificate Served over TLS

```bash
# Connect to authorized lab HTTPS endpoint: connect target can be
# a canary node while SNI/hostname matches the service name.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -CAfile ./lab-root-ca.pem \
  -verify_return_error \
  -showcerts < /dev/null
```

Distinguish failures cleanly:

- **TCP connection refused/timeout:** listener/routing/firewall issue, not proof of a certificate bug.
- **TLS alert/handshake failure:** possibly version, cipher, client-auth, or server policy mismatch.
- **Certificate verify error:** possibly SAN, CA, chain, time, EKU, or revocation/policy.
- **HTTP 401/403:** TLS likely succeeded; application-layer decision.
- **HTTP 200:** insufficient proof of the new cert if the client disabled verification.

Avoid `curl -k`/`--insecure` as acceptance evidence. If testing through an environment proxy, confirm requests truly hit the target node.

## 17. Safe Deployment and Rollback

### 17.1. Controlled Replacement Pattern

```text
Validated certificate/key bundle (version N+1)
          |
       Staging
          |
     Canary node
          |
     Health + TLS + app tests
          |
     Rolling deploy to remaining nodes
          |
     Observe served certificate / client success
          |
     Mark N+1 ACTIVE, retire N per policy
```

**Never overwrite active private keys/certificates in place without safe versioning/backups**, unless the platform provides atomic secret updates. Evaluate file permissions, secret mounts, atomic symlinks/renames, config validation, and reload strategies per product.

### 17.2. Lab Nginx Sequence Example

Once operations has staged new cert/key files in the proper lab path and updated config under change control:

```bash
# Validate config in authorized lab:
nginx -t

# Reload only after validation passes and with ops approval:
nginx -s reload
```

These commands **do not guarantee zero downtime**. Require health checks, proper authorization, change windows, telemetry, and rollback plans; never run directly in production just from seeing an example.

### 17.3. Rollback in Two Incident Categories

**Category A — new certificate is valid yet deployment failed:**

- Can revert to the previous cert/config **if the old cert remains unexpired, its key is uncompromised, and policy permits**.
- Restore routes/listeners, verify from clients, document root cause.
- Fix the pipeline promptly so replacement still finishes **before the old cert expires**.

**Category B — old key/certificate was compromised, misissued, or revoked:**

- **Never roll back to the old credential** even to restore temporary service.
- Use a verified fresh certificate/key; if needed, execute fallback recovery procedures.
- Coordinate with the CA, security incident commander, and service owner.
- Revoke dependent sessions/credentials and assess impact.

### 17.4. Checks During Rollout

- Are too many nodes restarting simultaneously?
- Did the new certificate load on **both IPv4 and IPv6**?
- Do SNI A and B receive their right certs, or did a default vhost serve the old cert?
- Do both fresh clients and session-resumption clients succeed?
- Do HTTP/2/3, mTLS, or VPN/EAP-TLS require reconnect/reauthentication?
- Are **TLS handshake failures, 5xx, 421, timeouts, or latency** rising?
- Are secret stores/CAs/accounts/monitoring healthy without permission losses?
- Has the rollback plan been tested within safe bounds?

## 18. Monitoring Beyond Expiration Dates

### 18.1. Observability Layers

| Layer | Metrics to Monitor | Common Trap |
|---|---|---|
| **CA/issuance** | Order state, issuance latency, validation failures, rate limits | Issued cleanly yet undeployed |
| **Certificate inventory** | Earliest `notAfter`, owner, SAN, issuer, key age | Inventory omits edge/standby |
| **Secret store/KMS** | Secret version, access errors, key availability, audit | Secret updated yet app didn't read it |
| **Deployment controller** | Desired vs. observed version, reload status, pod rollout | Secret changed yet running process still holds old cert |
| **TLS serving endpoint** | Served serial/fingerprint/`notAfter` per SNI/node | One LB IP hides multiple nodes |
| **Client success** | TLS verify errors, VPN/EAP rejects, API mTLS failures | TLS passes yet application fails |
| **Trust distribution** | % of clients holding new CA/truststore | Modern browsers pass while Java/IoT fail |
| **Security** | Unexpected issuance, key access, revocation changes | Potential misissuance/compromise |
| **Business SLO** | Login success, API errors, latency, availability | Cert rotated cleanly yet app broke |

### 18.2. Pipeline States to Track

```text
DISCOVERED
OWNER_ASSIGNED
RENEWAL_DUE
REQUESTING
ISSUED
VALIDATED
STAGED
CANARY
ROLLING
SERVING_VERIFIED
COMPLETED
FAILED_NEEDS_ACTION
REVOKED / RETIRED
```

Never collapse everything into `renewed=true`. Marking “renewed” solely on CA issuance **misses deployment, reload, and traffic-routing failures**.

### 18.3. Synthetic JSON Alert Sample

```json
{
  "alert_id": "pki-renewal-20261128-007",
  "event_type": "pki.certificate_renewal_at_risk",
  "observed_at": "2026-11-28T10:00:00Z",
  "service": "vpn-gateway-lab",
  "certificate_id": "lab-cert-007",
  "cert_fingerprint_sha256": "SHA256:EXAMPLE_ONLY",
  "not_after": "2026-12-28T00:00:00Z",
  "target_renewal_start": "2026-11-28T00:00:00Z",
  "owner": "network-platform-team",
  "pipeline_state": "ISSUED_NOT_DEPLOYED",
  "deployment_targets": 3,
  "targets_verified_new_cert": 0,
  "risk_priority": "high",
  "recommended_action": "validate_new_chain_and_rollout_with_canary"
}
```

Data is illustrative only. Base severity on **time remaining, impacted services/users, new-cert coverage, and completion feasibility**, not one static threshold across all certificates.

## 19. Runbook When Renewal Fails or Certificates Near Expiration

### Phase 1 — Scope the Impact

1. Confirm **certificate serial/fingerprint, issuer, SAN, `notAfter`**, and service owner.
2. Locate **all listeners/vhosts/regions/standbys/pods/devices** using the certificate.
3. Check **CA issuance logs** and deployment/secret sync paths.
4. Measure the certificate actively served to clients on each authorized endpoint.
5. Classify root cause: issuance fail, validation fail, key mismatch, trust chain, reload, client compatibility, or service routing.

### Phase 2 — Prioritize Actions

- If time remains: handle via normal change with canary and rollback.
- If closer to `notAfter` than total repair time: escalate to incident/change owner, prioritizing service protection.
- If already expired: confirm client/app outage and deploy a valid certificate under controlled emergency change.
- If private key compromise suspected: trigger **security incident**, never reverting to the old key.
- If mid root/intermediate migration: evaluate **offline client/old truststore** impact before cutover.

### Phase 3 — Remediate by Root Cause

| Symptom | Investigation Direction | Appropriate Fix |
|---|---|---|
| ACME authorization pending | DNS/HTTP/TLS challenges and CA account | Restore valid challenge path/permissions |
| CA issued yet app serves old cert | Secret version, reload, active/standby | Reconcile deployment, canary, verify live serving |
| Server sends right SAN yet client says untrusted | Missing intermediate, untrusted new root | Fix chain/trust distribution; never disable verify |
| Certificate not yet valid | `notBefore` and clock skew | Sync clocks, deploy already-valid cert |
| Key mismatch | Cert public key differs from listener key | Deploy matching keypair, fix secret ownership |
| Fails on IPv6 only | IPv6 listener/route/cert differs from IPv4 | Sync IPv6 config and test |
| Fails in one region/PoP only | Config drift, differing LB target | Fix node, roll out uniformly after canary |
| RADIUS/EAP-TLS rejected | Server cert chain/supplicant profile | Roll out trust and accurate server identity |
| Java mTLS API fails | Custom truststore, client cert, JVM reload | Update keystore/truststore and reconnect |
| Partner still pins old key | Pinning/client release not yet shipped | Coordinate migration and trust ahead of cutover |
| OCSP/CRL unreachable | Validation path/revocation service | Restore revocation reachability, apply proper fail policy |
| Cloud managed cert stuck inactive | Domain validation/CAA/listener binding | Fix validation/mapping and check provider status |

### Phase 4 — Verification and Post-Incident Review

1. **Fresh TLS handshakes** confirm chain, hostname, and certificate version across all targets.
2. Test app **positive and negative paths**, plus mTLS/VPN/802.1X where applicable.
3. Watch 5xx, TLS alerts, cert errors, and frontend/backend health.
4. Confirm old certificate is absent from standby/DR/secondary vhosts.
5. Document timeline, failure reason, fix, owner, and lessons learned.
6. Update automation SLAs, early alerts, CA outage plans, and inventory coverage.

## 20. Offline Lab: Calculating Renewal Schedules and Rollout Coverage

This lab uses **fixed synthetic dates and data**, opening no sockets, making no CA requests, issuing no certificates, and modifying no system configs.

### 20.1. Prompt

A team manages certificates for three services:

| Service | notAfter (UTC) | Issuance P95 | Deploy P95 | Verify | Rollback | Buffer | Policy lead |
|---|---|---:|---:|---:|---:|---:|---:|
| Web edge | 2027-02-26 | 2 days | 2 days | 1 day | 1 day | 7 days | 30 days |
| VPN gateway | 2027-01-27 | 3 days | 2 days | 2 days | 1 day | 7 days | 30 days |
| Internal mTLS | 2026-12-28 | 1 day | 1 day | 1 day | 1 day | 3 days | 10 days |

Compute `target_start` for each service and classify status relative to the assumed date **2026-11-28**.

### 20.2. In-Memory Python Code

```python
from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 11, 28, tzinfo=timezone.utc)

services = [
    {
        "name": "web-edge",
        "not_after": "2027-02-26",
        "issue": 2,
        "deploy": 2,
        "verify": 1,
        "rollback": 1,
        "buffer": 7,
        "policy_min": 30,
        "nodes_total": 3,
        "nodes_verified": 0,
    },
    {
        "name": "vpn-gateway",
        "not_after": "2027-01-27",
        "issue": 3,
        "deploy": 2,
        "verify": 2,
        "rollback": 1,
        "buffer": 7,
        "policy_min": 30,
        "nodes_total": 2,
        "nodes_verified": 1,
    },
    {
        "name": "internal-mtls",
        "not_after": "2026-12-28",
        "issue": 1,
        "deploy": 1,
        "verify": 1,
        "rollback": 1,
        "buffer": 3,
        "policy_min": 10,
        "nodes_total": 10,
        "nodes_verified": 2,
    },
]

def evaluate(item):
    expiry = datetime.fromisoformat(item["not_after"]).replace(
        tzinfo=timezone.utc
    )
    required_lead = sum(
        item[key] for key in ("issue", "deploy", "verify", "rollback", "buffer")
    )
    lead = max(required_lead, item["policy_min"])
    start = expiry - timedelta(days=lead)

    if NOW >= expiry:
        state = "EXPIRED"
    elif NOW >= start:
        state = "RENEWAL_DUE"
    else:
        state = "SCHEDULED"

    coverage = item["nodes_verified"] / item["nodes_total"]
    return start.date().isoformat(), state, coverage

for service in services:
    start, state, coverage = evaluate(service)
    print(
        service["name"],
        "target_start=" + start,
        "state=" + state,
        "verified=" + f"{coverage:.0%}",
    )
```

Expected output for this dataset:

```text
web-edge target_start=2027-01-27 state=SCHEDULED verified=0%
vpn-gateway target_start=2026-12-28 state=SCHEDULED verified=50%
internal-mtls target_start=2026-12-18 state=SCHEDULED verified=20%
```

**Note:** 50% or 20% coverage counts only **nodes verified with the new certificate in lab data**, not traffic distribution. If one node serves nearly all traffic, impact is not proportional to node count.

### 20.3. Extension Exercises

1. Change `NOW` to **2026-12-20**: which service has reached its renewal window?
2. Increase web edge issuance P95 from 2 to 20 days: does `target_start` shift when `policy_min` stays 30?
3. Add a certificate living only **7 days** while `required_lead` is 13 days. Why is that schedule infeasible?
4. Require `COMPLETED` only when `nodes_verified == nodes_total` and every client check passed.
5. If a new CA certificate changes issuer, add a `required_truststores_updated` gate prior to deployment.
6. If the old key was compromised, remove the rollback branch to old credentials.
7. Add IPv4/IPv6 and SNI-specific endpoints to detect stale certs remaining on one listener.

### 20.4. “Rollout Success” vs. “Service Healthy”

In the lab, separate two verification dimensions:

```text
certificate_rollout_success =
  all required endpoints serve expected certificate
  AND all required client trust / hostname checks PASS

service_recovery_success =
  certificate_rollout_success
  AND authentication / app probes PASS
  AND error rate / latency within bounds
```

An API with valid TLS returning **401/403 or 5xx** still needs app-layer investigation. Conversely, HTTP 200 through a client bypassing certificate verification **cannot prove PKI rollout success**.

## 21. Certificate Renewal Acceptance Matrix

| Test | Input/Scenario | Expected Outcome |
|---|---|---|
| Inventory completeness | One cert used across 3 listeners and 2 regions | All 6 certificate–endpoint bindings accurately tracked |
| Expiry calculation | Read `notAfter` UTC | Accurate remaining time and lead window |
| SNI multi-host | Two FQDNs on same IP | Each name serves matching SAN certificate |
| IPv4/IPv6 parity | Same FQDN has A and AAAA | Cert/chain/policy valid on both |
| Future `notBefore` | New cert not yet valid | Blocked from serving ahead of effective timestamp |
| Missing SAN | New cert omits required alias | Rejected pre-deploy |
| Key mismatch | Cert/key not a matching pair | Rejected or TLS load fails with alert |
| Unsupported key algorithm | Legacy/IoT client unsupported | Caught in canary; migration plan triggered |
| Missing intermediate | Leaf right name, broken chain | Validation fails; chain fixed |
| Intermediate changed | New issuer, compatible root trust | Client trust tests PASS pre-rollout |
| Root migration | Java client truststore un-updated | Alerted and cutover held to prevent outage |
| Cert pinning | Partner pins old public key | Updates coordinated prior to rekey |
| ACME HTTP-01 fail | WAF or route blocks validation | Job fails with alert and bounded retry |
| ACME DNS-01 fail | Wrong TXT propagation/API permissions | Clear diagnostic; not marked issued |
| CA unavailable | Order slower than SLA | Alert raised before exhausting buffer |
| Secret new, process old | Disk/Secret updated yet handshake serves old cert | Rollout marked incomplete |
| Active/standby | Standby holds stale cert | Failover test catches and fixes |
| Multi-region | One PoP returns old serial | Per-region alert and scoped rollback |
| Backend re-encryption | Public cert valid, upstream cert expired | Backend TLS fault surfaced separately |
| mTLS client cert | New valid client cert, server trusts CA | Auth and app authorization PASS |
| VPN client trust | Legacy client untrusts new issuer | Caught pre-cutover; verify kept enabled |
| EAP-TLS Wi-Fi | Supplicant receives new RADIUS cert | Login/reconnect PASSES per profile |
| Java truststore | Updated JKS/PKCS#12 | Fresh Java connections verify cleanly |
| Revocation | Cert revoked | New sessions denied; existing handled per policy |
| Compromised key | Old key leaked | Never roll back to compromised credential |
| Offline device | Missed new profile/cert before expiry | Bootstrap/remediation path available |
| Zero-downtime rollout | Canary/rolling node update | App SLO maintained with sufficient capacity |
| Audit | Cert ID, ticket, owner, timestamp recorded | Traceable to approved change |
| Rotation rollback | Valid new cert yet broken config | Safe rollback while old cert/key remain trusted |
| Expired cert incident | Unexpected expiration | Incident handled, client recovery and root cause verified |

Never replace this entire matrix with one `openssl x509 -checkend` run; that checks only one aspect of certificate lifecycle.

## 22. Common Mistakes

| Mistake | Consequence | Right Practice |
|---|---|---|
| **Waiting until expiry day to renew** | Zero margin for CA outages or rollback | Calculate pre-expiry lead windows |
| **Certificate issued = production ready** | Servers still serve old certs | Verify served cert per endpoint |
| **Checking only local cert files** | Misses other nodes, proxy caches, standbys | Run client-side TLS handshakes |
| **Testing only one FQDN** | An SNI virtual host still serves old cert | Inventory SANs and all vhosts |
| **Testing only IPv4** | IPv6 serves stale cert/chain | Verify both IPv4 and IPv6 |
| **Renewing with a compromised key** | Exposure persists | Rekey and revoke per incident response |
| **Confusing renewal with rekey** | Fails key-rotation policy | Check public keys and key records |
| **Disabling verify to fix cert errors** | Creates TLS/PKI bypass | Fix CA, SAN, chain, clock, policy |
| **Unplanned simultaneous root + leaf rotation** | Legacy clients lose trust | Migrate trust ahead of leaf cutover where appropriate |
| **Switching CA without updating Java/IoT truststores** | Failures hit specific client groups | Inventory client trust dependencies |
| **Installing leaf without required intermediates** | Chain building fails | Configure complete valid chains |
| **Assuming all cloud managed certs auto-renew** | Validation/listener bindings break | Monitor lifecycle in cloud provider |
| **`cert-manager` Secret changed = app reloaded** | Pods keep serving old credential | Test actual live TLS serving |
| **Overlooked certificate pinning** | Mobile/partner clients break on rekey | Plan pin rotations |
| **ACME DNS API key with zone-wide power** | Expanded blast radius if key leaks | Least privilege and auditing |
| **Sharing one private key across environments** | One leak compromises prod and staging | Separate keys per trust boundary |
| **No backup owner** | Renewals stall during staff absences | Clear primary + escalation owners |
| **Unlimited auto-retries** | Triggers rate limits or hides root causes | Exponential backoff and alerts |
| **Ignoring clock skew** | False not-yet-valid/expired failures | NTP, UTC, and monitoring |
| **Revoking old cert too early mid-migration** | Un-migrated nodes/clients break | Planned overlap unless key compromised |
| **Keeping old certs/keys indefinitely post-rollout** | Unnecessary credential surface | Retire per policy with evidence |
| **Rolling back to a compromised cert** | Restores uptime while reopening exposure | Recover via clean key/cert |
| **Checking TLS OK without app health** | Handshake succeeds while app errors | End-to-end health probes |
| **Logging private keys/passwords in debug logs** | Credentials leak to SIEM/logs | Sanitization, RBAC, secret hygiene |

## 23. Review Questions and Answers

**Q1 — Issued or served?** The CA issued a new website certificate, yet browsers still see the old serial. Is renewal complete?

**Answer:** **No.** Issuance does not prove the edge installed/loaded/served it. Inspect deployment hooks, reloads, SNI, IPv4/IPv6, CDN/regions, and live handshakes.

**Q2 — Renewing with the same key.** A service renews its leaf before expiry while reusing the old private key. Is this a rekey?

**Answer:** **No.** The new certificate gets a fresh serial/validity while keeping the same public key. Rekeying requires a new keypair and a certificate bound to the new public key.

**Q3 — Cannot roll back.** The old key is confirmed compromised and the new deployment failed. Should you restore the old cert/key quickly?

**Answer:** **No.** This is a security incident; recover using another clean credential and revoke the old one. Compromised keys are never valid rollback targets.

**Q4 — Chain.** A certificate is unexpired with the right SAN, yet a Java client distrusts it. Why?

**Answer:** The Java truststore lacks the right root/intermediate, the chain is broken, purpose/algorithm/policy mismatches, or Java reads a custom truststore. Verify rather than enabling trust-all.

**Q5 — Renewal window.** Issue P95 is 2 days, deploy 2, verify 1, rollback 1, buffer 7, policy min 30. What lead time is chosen?

**Answer:** `required_lead = 13` days; `target_lead = max(13, 30) = 30` days.

**Q6 — Short-lived certificates.** An mTLS certificate lives 7 days while a manual renewal workflow takes 10 days. Is setting a 30-day alert sensible?

**Answer:** Infeasible. Automate, reduce SLAs, alert by lifetime ratio/failure rate, and redesign the pipeline instead of using thresholds exceeding certificate lifespan.

**Q7 — Public vs. private CA.** CT logs show no internal mTLS certificate. Can you conclude it does not exist?

**Answer:** **No.** Private PKI is not required to log to public CT; consult internal CA inventories, keystores, MDM, and mTLS telemetry.

**Q8 — ACME and wildcards.** Is ACME HTTP-01 enough to issue a wildcard certificate?

**Answer:** No under standard challenge rules; wildcard authorization requires DNS-01 per CA policy and capability. Protect DNS API credentials carefully.

**Q9 — Wi-Fi EAP-TLS.** After swapping the RADIUS server cert to a new issuer, APs stay healthy yet laptops fail to connect. Why?

**Answer:** Supplicants distrust the new issuing CA/chain or expected server-name profiles mismatch. Push updated trust/profiles before cutover and test reconnect across OSes.

**Q10 — mTLS.** The server certificate renewed cleanly, yet a workload's client certificate expired. Can the API still fail?

**Answer:** Yes. mTLS authenticates **both directions**; a valid server cert does not fix an expired client cert. Track both lifetimes.

**Q11 — PKI and DNS/SNI.** One IP:443 serves three hostnames and the team only tested the default hostname. Is that enough?

**Answer:** **No.** Each SNI virtual host may hold a distinct cert; test each hostname, IPv4/IPv6, region, and default fallback.

**Q12 — Trust-anchor migration.** A new Root CA is installed on servers while old IoT devices do not yet trust it. Can you switch leaves immediately?

**Answer:** Do not cut over without planning trust migration. **Servers holding a root do not make clients trust it**; check IoT truststores, dual-trust/cross-signing where permitted, or device replacement plans.

**Q13 — Hot reload.** The Kubernetes Secret contains the new cert and ingress logs show no errors. Does that guarantee all traffic uses the new cert?

**Answer:** No. Verify every listener/hostname/node via fresh TLS handshakes, controller reloads, traffic, and app SLOs.

**Q14 — Revocation.** During routine HTTPS leaf rotation, must you immediately revoke the old cert in every situation?

**Answer:** Not uniformly. Follow policy/CA and migration plans; avoid leaving old credentials valid too long, yet premature revocation can break un-migrated nodes. On key compromise or misissuance, revoke urgently.

**Q15 — Testing.** `openssl x509 -checkend 2592000` prints OK. Does that guarantee the production site has no cert errors?

**Answer:** No. It checks only the **file's** expiration timestamp; verify chain, SAN, private-key match, served cert, client trust, and app health.

**Q16 — New cert serving yet 5xx spikes.** Should you close the change because TLS handshakes pass?

**Answer:** **No.** Inspect backend re-encryption, routing, proxy reloads, app health, connection pooling, and SLOs; acceptance includes application traffic.

## 24. Certificate Renewal Deployment Checklist

- [ ] Inventory all **public/private** certificates, issuers, serials, SHA-256 fingerprints, SANs/EKUs, `notAfter`, and owners.
- [ ] Map certificates to every active **listener/SNI/IP family/LB/region/pod/device**.
- [ ] Record client dependencies: OS/browsers, Java truststores, VPN profiles, RADIUS supplicants, IoT, partner pinning.
- [ ] Calculate renewal lead time from issuance/deploy/verify/rollback/buffer and policy rather than waiting until expiry.
- [ ] Alert on both issuance failures **and** deployment/serving failures.
- [ ] Distinguish renewal/reissue/rekey/CA rotation and know when a new key is mandatory.
- [ ] Keep private keys out of repos/logs/inventory; protect keys in KMS/HSM/vault where suitable.
- [ ] Verify new CSR/certificate SANs, EKUs, algorithms, `notBefore`/`notAfter`, and chains.
- [ ] For root/intermediate migrations, plan client truststore updates prior to cutover where suitable.
- [ ] Scope ACME/EST/SCEP or CA automation permissions and guard challenge/token secrets.
- [ ] Apply least privilege, auditing, and rotation to DNS API/CA account credentials.
- [ ] Maintain staging, canary, rolling deployment, health metrics, and safe rollback procedures.
- [ ] Verify actual application reloads/hot-reloads rather than trusting disk/Secret updates alone.
- [ ] Run fresh TLS handshakes verifying **served certificates**, SNI/SAN/CA across IPv4/IPv6 and regions.
- [ ] Test mTLS **both client and server**, VPN server/client, and EAP-TLS/RADIUS where relevant.
- [ ] Verify upstream certificate validation on backend TLS re-encryption legs.
- [ ] Never rely on `--insecure`, trust-all, or disabled hostname verification as a workaround.
- [ ] Maintain separate key-compromise rotation policies forbidding rollback to exposed keys.
- [ ] Keep system clocks synced; standardize logs and alerts on UTC.
- [ ] Monitor certificate serials/fingerprints, lifecycle states, deployment coverage, issuers, SLOs, and owners.
- [ ] Test allow/deny flows, fresh/resumed sessions, legacy clients, HA/DR, and proxies/CDNs.
- [ ] Post-cutover, retire old certs/keys per policy and confirm no stale nodes remain.
- [ ] Record tickets, approvers, versions, acceptance evidence, and post-change reviews.
- [ ] Maintain emergency procedures for CA outages, missing trust, secret leaks, or expired certs.
- [ ] Audit periodically for “orphan” unowned certificates and unmonitored endpoints.

## 25. References

- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate structure, validity, chain/path validation, usage, and CRLs.
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://www.rfc-editor.org/rfc/rfc8555): automated issuance, renewal, and certificate management.
- [RFC 8737 — Automated Certificate Management Environment (ACME) TLS-ALPN Challenge Extension](https://www.rfc-editor.org/rfc/rfc8737): TLS-ALPN-01.
- [RFC 8659 — DNS Certification Authority Authorization (CAA) Resource Record](https://www.rfc-editor.org/rfc/rfc8659): publishing authorized CAs for a domain.
- [RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP)](https://www.rfc-editor.org/rfc/rfc6960): revocation status checking.
- [RFC 6962 — Certificate Transparency](https://www.rfc-editor.org/rfc/rfc6962): public PKI issuance transparency logs.
- [RFC 7030 — Enrollment over Secure Transport](https://www.rfc-editor.org/rfc/rfc7030): EST and client/device enrollment workflows.
- [RFC 8894 — Simple Certificate Enrolment Protocol](https://www.rfc-editor.org/rfc/rfc8894): SCEP in device/enterprise PKI environments.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake, authentication, and key establishment.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): validating DNS/IP identities and endpoint certificates.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): requirements and recommendations for secure TLS/DTLS.
- [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): TLS configuration and operations.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle principles and cryptographic key management.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity, resource access policy, and enforcement points.
- **Official documentation for your deployed CAs, ACME clients, Nginx/HAProxy/Envoy, cloud load balancers, `cert-manager`, MDM, and RADIUS:** always verify exact version features before applying to production.

**Takeaway:** **Pre-expiry certificate renewal is an end-to-end PKI lifecycle**, not just fetching a new PEM file. Know **where each certificate resides, which names it serves, who owns it, when it expires, which key/CA backs it, and which clients must trust it**; then **issue and validate artifacts, roll out gradually, verify live served certs, confirm healthy services, and safely retire old credentials**. Never skip certificate checks, leak private keys, or revert to compromised keys under outage pressure.
