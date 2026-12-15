# Certificate Inventory and Expiring Certificate Detection

A service can run reliably for months and suddenly stop serving HTTPS, VPN, or Wi-Fi authentication simply because a **digital certificate expired**. Impact extends well beyond a single website: partner APIs fail, VPN gateways stop authenticating, devices drop off 802.1X networks, or microservices break mutual TLS (mTLS). Often the hardest problem is not reading an expiration date, but **knowing where every certificate lives, which ones are actively served, who owns them, and replacing them before outages occur**.

**Certificate inventory** is the process of recording, reconciling, and maintaining certificate lifecycle metadata: identity, purpose, owner, deployment locations, CA relationships, validity, status, and renewal plans. **Expiring certificate detection** builds actionable observability and early warnings, followed by verifying that **the new certificate is actively served at every termination point**—not merely issued inside the PKI.

In the **SECURITY_NETWORK_SECURITY** module, certificate governance links directly to TLS, VPNs, firewalls, NAC/802.1X, IDS/IPS, DNS security, Wi-Fi, network segmentation, and cloud. This lesson focuses on **observability, defensive operations, controlled automation, and incident response**. It requires no access to real system private keys or unauthorized network scanning.

> **Core principle:** an unexpired certificate in the CA or secret store **does not prove** the service is serving it; a passing HTTPS probe from one vantage point **does not prove** all nodes, hostnames, clients, and standby paths pass.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **certificate inventory**, **asset inventory**, **certificate discovery**, and **certificate lifecycle management**.
2. Read key X.509 fields accurately: **Subject, Subject Alternative Name (SAN), Issuer, Serial, Not Before, Not After, fingerprint, and Extended Key Usage**.
3. Distinguish **leaf certificates, intermediate CAs, roots/trust anchors, server certificates, client certificates**, and non-TLS certificates.
4. Identify inventory sources across **CA/PKI, load balancers, CDNs, reverse proxies, API gateways, VPNs, RADIUS/NAC, endpoints, Kubernetes, and cloud certificate managers**.
5. Design an **inventory schema, certificate–service–endpoint–owner relationships, and desired-vs.-observed state reconciliation**.
6. Calculate remaining lifetime, classify risk, configure **multi-tier alerts with owners/escalation**, and avoid duplicate noise.
7. Use **OpenSSL, PowerShell, and `keytool`** in read-only mode to collect authorized metadata.
8. Design **renewal, deployment, verification, revocation, and rollback workflows** without exposing private keys.
9. Investigate cases where **renewal succeeded yet endpoints still serve the old certificate**, standby nodes expire, or trust chains break.

## 2. What Problem Do Certificates Solve in Networks?

An X.509 certificate holds a **public key, certified identity or attributes, validity dates, algorithms/signatures, and extensions**, signed by a CA or conforming to the active trust model. Clients rely on **trust chains and validation policies** to decide whether to trust that public key for a specific purpose.

~~~text
         PKI / CA hierarchy
                 |
           Root / Trust anchor
                 |
          Intermediate CA
                 |
       +---------+----------+
       |                    |
  TLS server cert      Client/workload cert
       |                    |
  HTTPS/VPN/API         mTLS/802.1X/EAP-TLS
       |                    |
    Server identity     Client identity
       \                    /
         Policy + authorization
~~~

**Certificates do not grant business privileges.** An mTLS client with a valid certificate can still be denied an API if it lacks authorization. Likewise, an HTTPS server with a valid certificate may still fail at the app or firewall layer.

### Certificate Types in Inventory Scope

| Type | Usage Examples | What to Inventory? |
|---|---|---|
| **TLS server leaf** | Websites, APIs, proxies, databases, VPN portals | SAN, issuer, expiry, TLS termination points, trust policy |
| **TLS client leaf** | mTLS API clients, service meshes, managed machines/apps | Client identity, issuance scope, install location, owner, rotation |
| **802.1X/EAP-TLS** | Laptops, Wi-Fi devices, RADIUS auth servers | Client and server certs, CA trust, onboarding/offboarding |
| **VPN peer/gateway** | IPsec/IKEv2 or certificate-based VPN portals | Peer identity, chain, expiry, rollover, fallback |
| **Intermediate CA** | Enterprise issuing CAs signing leaves | Validity, issuance capability, path building, dependent CAs |
| **Root/trust anchor** | Enterprise trust stores, devices, runtimes | Trust rollout, lifecycle, controlled replacement |
| **Other X.509 types** | S/MIME, code signing, device/system signing | Separate policies; do not lump into TLS server testing |

**SSH host keys, API tokens, OAuth access tokens, and passwords are not X.509 certificates by default.** They also need lifecycle management, yet belong in **separate secret inventories or typed object models** rather than applying X.509 `Not After` checks indiscriminately.

## 3. Four Data Layers: Issued, Stored, Deployed, and Observed

A PKI can issue a certificate that never reaches a service. Conversely, an app may serve a certificate absent from the central store.

| State to Observe | Source Examples | Question Answered |
|---|---|---|
| **Issued** | CA database, ACME records, PKI portal | Which cert did the CA issue, when, and for whom? |
| **Stored** | Secret managers, certificate stores, keystores, vaults | Which cert resides in a store or on a host? |
| **Deployed** | IaC, ingress TLS Secret refs, LB listeners, gateway policies | Which cert is the service configured to use? |
| **Observed/served** | Endpoint TLS handshakes, synthetic probes, gateway telemetry | Which cert do real clients actually receive on this path? |

~~~text
    [PKI / CA issued certificates]
                  |
                  v
       [Secret / Certificate Store]
                  |
                  v
       [Deployment / Config Owner]
          /           |           \
         v            v            v
     [Edge]       [Origin]     [Service mesh]
         |            |            |
         +------------+------------+
                      |
                 [Live probes]
                      |
                 Compare / Alert
                      |
               [Service + Owner]
~~~

**The biggest operational blind spot:** CA reports a new cert issued, yet **serving nodes or standby paths still present the old certificate**. Counting certs in a store or checking CA timestamps alone cannot protect availability.

### One Certificate Does Not Mean One Endpoint

- One wildcard/multi-SAN certificate can serve **many hostnames**.
- One hostname can route across **multiple IPs, CDN POPs, load balancers, and origins**.
- One gateway can host **multiple certificates chosen by SNI/ALPN or policy**.
- One service can hold **both server and client certificates** for different flows.
- One keystore file can contain multiple aliases while the app selects only one.

Your inventory schema must support **many-to-many** relationships with historical tracking.

## 4. X.509 Fields to Read Accurately

| Field | Meaning | Inventory Notes |
|---|---|---|
| **Subject** | Subject identity/attributes per cert format | CN alone is insufficient for modern HTTPS hostname validation |
| **SAN** | Certified DNS names, IPs, or other identities | May list many names; wildcards have strict matching limits |
| **Issuer** | Issuing CA display name | Issuer name alone does not uniquely identify a CA key |
| **Serial number** | CA-assigned value distinguishing its issued certs | Combine with issuer/CA identity to identify uniquely |
| **Not Before** | Start of validity window | New certs may not yet be effective during tests |
| **Not After** | End of validity window | Primary anchor for expiration alerting |
| **Public key / algorithm** | Public key and algorithm | Private key is never needed or allowed to read this |
| **Signature algorithm** | How issuer signed the certificate | Check against security baselines, not just CA name |
| **Key Usage / EKU** | Permitted usages in validation contexts | `serverAuth`/`clientAuth` never replace app authorization |
| **Basic Constraints / CA** | Whether cert acts as CA and path limits | Critical when inventorying intermediates/roots |
| **SKI/AKI** | Links subject and issuer keys | Essential when CAs share names or cross-sign |
| **Fingerprint** | Hash of the full DER-encoded certificate | Uniquely identifies cert bytes; not a service ID |

### Fingerprint, Serial, and Alias Differ

A **SHA-256 fingerprint** uniquely identifies **exact certificate content**. Reissuing a certificate changes the fingerprint even if Subject and SAN remain unchanged. A **serial number** is meaningful only alongside its issuing CA. A **keystore alias** is a local label chosen by admins/apps and need not match SANs.

Store **fingerprint + issuer/serial + SAN + deployment binding** to separate old vs. new certs and pinpoint which node serves which.

### Never Judge Trust from One Field

An unexpired certificate can still fail due to **SAN mismatch, missing CA in trust store, broken chain, wrong EKU, revocation, or rejected algorithms**. Expiry tracking is one pillar of PKI governance, not a complete TLS security check.

## 5. Not Before, Not After, Timezones, and Remaining Lifetime

X.509 validity boundaries use **Not Before and Not After** per client validation rules. Normalize timestamps to **UTC** for calculations and storage, converting to operator local timezones only for UI display.

### Hypothetical Calculation Example

~~~text
Not Before (UTC):    2026-07-01 00:00:00Z
Not After  (UTC):    2026-12-31 23:59:59Z
Observed at (UTC):   2026-12-17 00:00:00Z

Remaining = NotAfter - ObservedAt
          = 15 days minus 1 second
          (exact remaining duration, not rounded calendar days)
~~~

Alerting classifications:

- **`EXPIRED`:** observed time passed `Not After` per validity rules.
- **`NOT_YET_VALID`:** current time precedes `Not Before`.
- **`EXPIRING_SOON`:** falls inside the alert window defined **by risk and lead time**, not one rigid universal standard.
- **`VALID_FOR_NOW`:** within validity window, though not implying trust/identity PASS.
- **`UNKNOWN`:** unable to collect trustworthy metadata or probes failed.

**Never round days in a way that hides the final hours.** A certificate expiring at UTC midnight hits teams in Vietnam (UTC+7) in the morning. Comparing display date strings without timezone awareness delays alerts dangerously.

### Three Sources of Time Skew

1. **Wrong monitoring clock:** causes premature or missed alerts.
2. **Wrong client/server clock:** triggers false not-yet-valid or expired rejections while other machines work.
3. **Inconsistent log timestamps:** complicates correlating deploy, renewal, and handshake failure events.

Sync clocks from trusted NTP sources, log **timestamps with timezones**, and check clock skew during incidents.

## 6. Mapping Where Certificates Can Live

Start inventory from **usage points and issuance systems**, not from PEM files found on a single host.

| Area | Certificate Examples | Inventory/Telemetry Source |
|---|---|---|
| **Public edge** | CDN, WAF, reverse proxy, public LB | Provider/API, listener configs, SNI live probes |
| **Origin/private app** | API gateway, web server, service TLS | IaC, app config, secret stores, internal probes |
| **Internal network** | VPN, RADIUS/EAP-TLS, management gear, Wi-Fi controllers | Device inventory, controllers, PKI, endpoint management |
| **Cloud** | Managed certs, listeners, private endpoints, workload secrets | Cloud cert managers, API audits, LB configs |
| **Kubernetes/containers** | Ingress TLS Secrets, `cert-manager` Certificates, mesh workloads | Authorized cluster APIs, controller events, live service probes |
| **Runtime/OS** | Windows Cert Store, Java keystores, PKCS#12, trust bundles | MDM/EDR, `keytool`, OS inventory, app owners |
| **Database/messaging** | Database TLS, message brokers, MQTT, queue gateways | Service configs, cert file metadata, authenticated probes |
| **Internal CA** | Intermediates, issuing CAs, subordinate CAs | CA database, HSM/PKI inventory, trust-store rollout |
| **Customers/partners** | API mTLS clients, contracted peer certs | API management, partner registries, contract owners |
| **DR/backup** | Standby ingresses, failover gateways, backup regions | Backup IaC, offline manifests, approved failover drills |

**Never run broad Internet scans** hunting assets merely because domains resemble your company name. Discovery must rely on **asset inventories, authorized probes, and approved data sources**. High-volume scans or probing multiple TLS variants can trigger alerts or load and require explicit authorization.

### “Hidden” Certificates in Easy-to-Miss Places

- **Client** certificates on laptops, network devices, IoT, or service accounts.
- Intermediate CAs inside **chain bundles** that do not appear as endpoint leaves.
- Java keystores containing multiple aliases where the app reads a specific alias.
- TLS on non-default ports such as **8443, 9443**, or database ports.
- Long-offline branch devices holding stale CAs/certificates.
- Connections active only during **DR, blue/green deploys, or failover**.

Sound inventory integrates **app owners, configurations, and operations**, not just edge scanners.

## 7. Low-Impact Discovery and Verification

Combine three complementary collection methods:

1. **API/inventory-based:** pull issued certificates, listener configs, secret references, CA records, and asset registries.
2. **Host/container-based:** on managed hosts, read authorized certificate store/keystore metadata without exporting private keys.
3. **Connection-based:** initiate legitimate TLS connections to target hostnames/ports to observe the actually presented certificate.

~~~text
  CA/PKI issued list ----+
                        |
  Secret/store metadata -+--> Normalize --> Link to asset/owner
                        |                       |
  LB/Ingress config -----+                       v
                        |                 Desired deployment
  Live SNI probe --------+                       |
                                                v
                                      Compare observed served cert
                                                |
                                           Drift / expiry alert
~~~

### Why Active Probes Miss Things

- Load balancers sit in front of **multiple backends/nodes**: one probe hits only one node.
- CDNs operate **many POPs**: a clean test locally misses a stale POP elsewhere.
- One IP serves **multiple SNI hostnames**: probing without SNI returns a default certificate.
- Services reachable only over **VPN, private DNS, IPv6, or management networks**.
- Endpoints enforcing **mTLS**: uncertified probes fail before completing observation.
- Protocols using **STARTTLS** or custom handshakes invisible to plain HTTPS probes.

**Probe failure does not mean the certificate expired.** Routing, DNS, ACLs, mTLS, proxies, app downtime, or tool errors can fail probes. Log **`UNKNOWN`/`INCONCLUSIVE`** and corroborate across sources.

### When to Avoid Direct Probing

Skip direct probes on fragile devices, rate-sensitive endpoints, unauthorized ports, custom protocols, or systems allowing reads only via a management plane. Prefer **API/telemetry and owner confirmation**, adding approved probes only if truly needed.

## 8. Inventory Schema: From “Cert File” to “Owned Service”

Maintain **one certificate record** linked to **many deployment/observation records**, rather than stuffing everything into one hostname column.

| Group | Suggested Fields | Meaning |
|---|---|---|
| **Certificate identity** | SHA-256 fingerprint, serial, issuer identifier | Distinguishes cert versions |
| **Certificate metadata** | Subject, SAN, `NotBefore`, `NotAfter`, EKU, algorithm | Defines purpose and validity |
| **PKI source** | CA, trust domain, issuance request/order, source system | Traces issuance and renewal history |
| **Service binding** | Service ID, owner, environment, criticality | Establishes accountability and impact |
| **Deployment binding** | Endpoint, SNI, port, protocol, LB listener, secret ID, namespace | Tracks where the cert is configured |
| **Observation** | Served fingerprint, `observed_at`, source/region, verify outcome | Confirms what clients actually receive |
| **Renewal** | Manual/ACME/controller/CA API, lead time, last attempt, next action | Operationalizes lifecycle |
| **Incident/change** | Ticket, expiry alert, change window, rollback owner | Audit trail for decisions |
| **Security** | Trust policy, revocation status if checked, exception expiry | Prevents equating validity dates with security |
| **Lifecycle** | Active, standby, planned, replaced, revoked, archived | Suppresses false alerts on retired certs |

### Example Inventory Object (Synthetic Data)

~~~yaml
certificate:
  fingerprint_sha256: "SHA256_EXAMPLE_FINGERPRINT_NOT_REAL"
  subject: "CN=api.example.test"
  san_dns:
    - "api.example.test"
  issuer: "Example Issuing CA"
  serial: "EXAMPLE_SERIAL"
  not_before_utc: "2026-09-01T00:00:00Z"
  not_after_utc: "2026-12-31T23:59:59Z"
  purpose: "serverAuth"
  lifecycle: "active"

service:
  id: "service-api-prod"
  criticality: "high"
  owner_team: "api-platform"
  escalation_group: "oncall-api"

deployment:
  endpoint: "api.example.test:443"
  tls_termination: "public-edge"
  region: "region-a"
  sni: "api.example.test"
  observed_fingerprint: "SHA256_EXAMPLE_FINGERPRINT_NOT_REAL"
  observed_at: "2026-11-28T05:00:00Z"

renewal:
  method: "managed-certificate-workflow"
  last_renewal_check: "2026-11-27T00:00:00Z"
  next_action: "verify-all-edge-nodes"
~~~

This is **not a product-standard schema**; all domains and values are illustrative. In production, normalize into separate **certificate**, **deployment**, **endpoint**, **service**, and **observation history** tables to model one cert across many deployments and one endpoint serving multiple SNI certs.

### Critical Data Hygiene Rules

- Every service needs a **primary owner and escalation owner**—never leave “team unknown” unresolved.
- Retired certificates still sitting in vaults must be marked verified-retired to prevent alert fatigue.
- **Revoked** certificates must never look healthy just because `NotAfter` is distant.
- Separate **cert inventory records** from **deployment records**; renewing a cert creates a new fingerprint, not a new service.
- With secret managers, **never copy private keys into inventory**; store only references/metadata with scoped read controls.

## 9. Risk and Impact Classification

Not every expiring certificate carries identical urgency. A public website leaf serving millions differs from a retired staging cert, while an **intermediate CA** backing dozens of internal systems carries greater blast radius than a single leaf.

| Factor | Risk Increases When | Example |
|---|---|---|
| **Criticality** | Revenue, IAM, VPN, DNS, database, management | Remote-access VPN auth fails |
| **Blast radius** | Many services/assets share cert/CA | Issuing CA serving EAP-TLS and mTLS |
| **Exposure** | Public, partners, multi-region, distributed devices | CDN with many hostnames/POPs |
| **Renewal complexity** | Manual approval, external CA, hard-to-update gear | Manually loaded network appliance cert |
| **Lead time** | Long issue, deploy, test, rollback durations | Hardware needing quarterly maintenance windows |
| **Ownership clarity** | No owner, stale accounts, vendor dependency | Partner webhook lacking clear owner |
| **Observability** | No probes, logs, or accurate inventory | Certificate hidden in a DR site |
| **Security posture** | Suspected private key leak, CA trust shift, broken chain | Unexpired cert needing urgent revocation |

### Track Remediation Time, Not Just Expiration Date

~~~text
Time to expiry
     |
     +-- Detection + triage time
     +-- Approval/issuance time for new cert
     +-- Secret/config update and rollout time
     +-- Cross-endpoint/client testing time
     +-- Error + rollback contingency time

Alert lead time must exceed total required work
plus buffer matched to service criticality.
~~~

14 days remaining is **critical** if vendor sign-off takes three weeks; a daily auto-rotated cert needs alerts on **consecutive renewal failures and remaining lifetime**, not a 30-day threshold.

## 10. Designing Pre-Expiry Alert Thresholds

Thresholds can start at **45/30/14/7/1 days** or equivalent policy tiers, then tune by **criticality, renewal lead time, automation, and maintenance calendars**. These are **illustrative suggestions**, not rigid mandates.

| Example Tier | Trigger Condition | Primary Action |
|---|---|---|
| **Planning** | ≤ 45 days left, for systems needing prep | Open work item; confirm owner and renewal path |
| **Warning** | ≤ 30 days left | Verify renewal job; prep deploy/compatibility tests |
| **High** | ≤ 14 days left | Escalate to service owner/on-call; confirm swap schedule |
| **Critical** | ≤ 7 days left | Trigger emergency workflow; track actively until verified |
| **Immediate** | ≤ 1 day left or expired | High-severity incident per impact; verify live paths |
| **Unknown health** | Missing fresh observation or failing probes | Investigate telemetry gap; never label expired without proof |

### Illustrative Alerting Logic

~~~text
For each active deployment:
    Find observed served certificate when available
    Compare with approved certificate/PKI metadata
    Calculate remaining lifetime in UTC

    If deployment is active and certificate already expired:
        Raise immediate incident according to service severity
    Else if time remaining <= renewal lead time:
        Select planning/warning/high/critical by policy
        Link to owner, service, endpoint and change ticket

    If observation is stale or missing:
        Raise visibility/inventory health alert separately

    Do not mark renewal complete until
    all required deployment endpoints are verified.
~~~

**Never evaluate every vault cert identically as if all were active.** Factor in **deployed/observed** status, impact, and approved replacements. Conversely, **never overlook intermediates/roots**: shared CA/trust certs warrant dedicated alerts and longer lead times.

### Expiration Boundary Precision

Compute **remaining seconds** or exact durations before grouping into dashboard buckets. Never store rounded integer days alone: 23 hours left must not display as “1 day” and trick operators into thinking a full workday remains.

## 11. Actionable Alerts: Tying Certificates to Owners and Actions

A quality alert includes at minimum:

~~~text
Alert type:          CERT_EXPIRING_SOON
Service / owner:     [service ID + team/on-call]
Environment:         [prod/staging/DR]
Certificate:         [SHA-256 fingerprint + issuer/serial]
Deployment:          [FQDN:port/SNI, node/region]
NotAfter UTC:        [timestamp]
Remaining:           [duration]
Data source:         [CA/secret/API/live probe]
Last verified:       [timestamp]
Criticality:         [high/medium/low]
Renewal status:      [scheduled/failed/pending/unknown]
Ticket:              [work item]
Expected action:     [renew, deploy, test, acknowledge]
Escalation:          [on-call/owner]
~~~

### Cutting Noise Without Hiding Incidents

- **Deduplicate** by certificate + service/deployment + severity window, avoiding hundreds of tickets for one fingerprint across nodes.
- **Never hide partial coverage**: list every node/edge still serving a different certificate even under the same hostname.
- Track acknowledgement, owner, next action, and last update timestamp.
- Escalate when owners do not respond or **renewal jobs fail repeatedly**, not just on countdown ticks.
- When one node updated yet another did not, keep the alert open under **incomplete deployment**.
- Exceptions require expiration dates and approvers; forbid indefinite snoozing on production certificates.

**Keep measurements fresh.** If the last probe ran 20 days ago, never claim “actively served cert has 40 days left” as live truth.

## 12. Renewal Workflow: Issuance Is Not Successful Deployment

Controlled operational lifecycle:

~~~text
  [Inventory + Owner]
          |
          v
  [Threshold / Renewal schedule]
          |
          v
  [Issue / Reissue certificate]
          |
          v
  [Validate SAN, chain, key usage]
          |
          v
  [Store private key securely]
          |
          v
  [Deploy to every approved endpoint]
          |
          v
  [Reload / Rotate without undue outage]
          |
          v
  [Live handshake and app tests]
          |
          v
  [Update inventory + close alert]
~~~

**Separation of responsibilities:** the PKI/CA team handles issuance, application/platform owners handle deployment, gateway owners manage listeners, and SOC/operations verifies live observations.

### Manual, Automated, and Managed Certificates

| Approach | Advantages | Risks to Manage |
|---|---|---|
| **Manual issuance/renewal** | Flexible for legacy gear and bespoke PKIs | Easy to forget, person-dependent, error-prone |
| **ACME/automation** | Auto-issues/renews with domain checks | Challenge, DNS, permission, quota, propagation, deploy-hook failures |
| **Cloud managed certificate** | Provider handles issuance/distribution | Does not automatically cover every cert/domain/CA or origin |
| **Internal CA autoenrollment** | Scales across domain-joined/MDM fleets | Depends on CA availability, policy, trust distribution |
| **Service mesh/workload identity** | Short-lived certs rotated by controller | Controller/identity/clock bugs impact many services |

**Never equate auto-renewal with auto-deployment.** A job succeeding at the CA while the gateway fails to reload or apps keep mounting stale secrets still serves expiring certs.

## 13. ACME, Authorization Proofs, and Renewal Failure Modes

**Automated Certificate Management Environment (ACME)** automates certificate lifecycles in compatible stacks. Depending on CA and app requirements, domain control uses matching challenges.

| Challenge/Stage | What to Monitor |
|---|---|
| **HTTP-01** | HTTP domain routes and serves challenge cleanly; watch proxies/WAFs/redirects/DNS |
| **DNS-01** | Permissions to update TXT records; watch propagation, split DNS, API scopes |
| **TLS-ALPN-01** | Proper endpoint and ALPN challenge handling; watch LBs/proxies |
| **CA rate limits/quotas** | Retry loops hit throttling and delay issuance |
| **Certificate issuance** | Verify SAN and issuer/policy, not just job `SUCCESS` |
| **Secret deployment** | Confirm files, secret versions, listeners, and workloads reload |
| **Verification** | Confirm all required hostnames/regions/routes serve the new cert |

Not all CAs support every challenge or certificate type. Diagnose using **provider docs, ACME client version, DNS/HTTP configs, and job logs**.

### Monitor Every Pipeline State

Separate states cleanly:

~~~text
RENEWAL_REQUESTED
CA_VALIDATION_PENDING
CERTIFICATE_ISSUED
SECRET_STORED
DEPLOYMENT_IN_PROGRESS
DEPLOYED_NOT_VERIFIED
SERVING_NEW_CERTIFICATE
APPLICATION_VALIDATED
RENEWAL_CLOSED
~~~

If automation stops at **`CERTIFICATE_ISSUED`**, keep endpoint expiry alerts **open**. Conversely, if a previously failed job later self-healed, compare against the live served certificate rather than staying stuck on stale failure flags.

## 14. Inspecting Certificate Metadata with OpenSSL

In an authorized system, **OpenSSL** reads public X.509 metadata and probes specific TLS endpoints. These commands **create no certs, export no private keys, and change no server configs**. Note OpenSSL version, as syntax/output varies.

### 14.1. Inspecting a Public Certificate File

~~~bash
openssl version

openssl x509 \
  -in server-public-cert.pem \
  -noout -subject -issuer -serial -dates \
  -fingerprint -sha256

openssl x509 \
  -in server-public-cert.pem \
  -noout -ext subjectAltName
~~~

**`server-public-cert.pem`** holds an owner-authorized public certificate, **never a private key**. Record fingerprint, issuer, SAN, and both validity dates. For multi-cert chain files, distinguish **leaf vs. intermediate**—never mistake an intermediate's `NotAfter` for the leaf's expiry.

### 14.2. Checking Expiry Windows with `-checkend`

~~~bash
# 2,592,000 seconds = 30 days; adjust threshold per policy
openssl x509 \
  -in server-public-cert.pem \
  -noout -checkend 2592000
~~~

On supporting OpenSSL versions, exit code **0** indicates the certificate **does not expire within the specified seconds**, while **non-zero** indicates expired or expiring within that window—though file-read errors also return non-zero. In automation scripts, **separate file/tool errors from expiry outcomes** rather than flagging broken paths as expired certs.

### 14.3. Observing What Certificate an Endpoint Serves

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -showcerts
~~~

**Replace `api.example.test` strictly with an authorized endpoint.** This establishes a TLS connection and prints presented certs. **`-servername`** sends SNI; **`-verify_hostname`** checks DNS identity; **`-verify_return_error`** ensures verification failures affect the return status.

When capturing evidence:

1. Record hostname, port, actual resolved IP, SNI, network vantage point, and timestamp.
2. Identify the **presented leaf** and chain intermediates.
3. Match the leaf fingerprint against inventory/secret manager.
4. Track `NotAfter`, SAN, and trust/hostname results separately.
5. For multi-node/multi-region endpoints, never generalize from a single probe.

**`-showcerts` displays certificates sent by the peer**, not proving every client can build a full valid chain. Your test box's trust store may differ from JVMs, mobile OSes, or network appliances used in production.

### 14.4. Probing a Specific IP While Preserving SNI

~~~bash
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
~~~

**`192.0.2.20`** is a documentation IP, not a real test target. This pattern highlights that **transport IP and hostname identity can be decoupled**. Substitute strictly authorized IPs, such as a single backend node behind your load balancer.

### What OpenSSL Does Not Do for You

- Does not map a leaf certificate across every consuming service without an inventory.
- Does not prove the certificate can auto-renew or auto-deploy.
- Does not verify app authorization from a TLS handshake.
- Does not represent all trust stores, CDN POPs, IPv6 paths, or app ports.
- Must never justify skipping hostname/CA verification to get a PASS.

## 15. Read-Only Inventory on Windows, Java, and Internal Appliances

Many enterprise certificates reside in OS stores, keystores, or network appliances unpublished over public HTTPS. Use strictly authorized read-only accounts.

### 15.1. Windows Certificate Store

~~~powershell
# Certificates in the machine Personal store
Get-ChildItem Cert:\LocalMachine\My |
  Select-Object Subject, Issuer, NotBefore, NotAfter, Thumbprint

# Certificates in the current user Personal store
Get-ChildItem Cert:\CurrentUser\My |
  Select-Object Subject, Issuer, NotBefore, NotAfter, Thumbprint
~~~

**`LocalMachine\My`** and **`CurrentUser\My`** are specific stores, not the entirety of Windows certificate/trust stores. A certificate present in a store is not necessarily bound to IIS, VPN, or RADIUS. Verify **service bindings** via authorized configuration queries.

Never export certificates with private keys, alter stores during read-only inventory, or paste private keys into tickets. **Thumbprint** identifies the cert; normalize hash/formatting when reconciling with inventory.

### 15.2. Java Keystore/Truststore

~~~bash
keytool -list -v \
  -keystore ./service-truststore.p12 \
  -storetype PKCS12
~~~

Reads authorized keystore metadata, prompting for passwords **via secure input**. Never supply passwords in CLI flags or logs. Visible details include **alias, entry type, owner/issuer, serial, validity, and chain length** per entry type.

**The Java runtime may read a different keystore/truststore than the file you inspected.** Check app flags, container images, JVM paths, and secret mounts. A valid certificate in a truststore does not prove the app serves it as a server cert.

### 15.3. Network Devices, VPNs, and Appliances

For firewalls, VPN concentrators, RADIUS/NAC, Wi-Fi controllers, or load balancers:

- Prefer **vendor-supported read-only APIs/CLIs**.
- Capture serial/fingerprint, SAN/identity, `NotAfter`, and role/binding.
- Track certificates for **management HTTPS, VPN peers, EAP servers, and mTLS** as separate roles.
- Inspect accompanying trust chains/CA certificates.
- Verify active/standby HA synchronization.
- If devices disallow safe public-cert export, read API metadata or probe authorized listeners.

Never assume all certificates uploaded onto an appliance are active. Verify **certificate bindings** and **live served paths** separately.

## 16. Cloud and Kubernetes: Why Renewed Certs Still Expire

Cloud/Kubernetes stacks layer certificate storage:

~~~text
           [CA / Managed Certificate Service]
                         |
                    [Secret Store]
                     /       \
                    v         v
             [Ingress/LB]  [Workload/mTLS]
                    |         |
                 Endpoint    Service mesh
                    |         |
                 TLS probe + workload telemetry
                         |
                  Inventory compare
~~~

### 16.1. Cloud Certificate Managers

Providers auto-issue/renew certain certs, yet **coverage varies by service and certificate class**. Verify:

1. Is the cert provider-managed for renewal or **manually imported**?
2. Which **LB listeners, API gateways, CDN distributions, or endpoints** attach it?
3. Are multiple **regions/accounts/subscriptions** involved?
4. Do origins or backend servers use **separate TLS certs**?
5. Do ongoing renewals require valid DNS/domain validation?
6. Upon renewal, do all failover/edge nodes sync within acceptable windows?

**Managed certificates do not manage downstream certs behind the gateway.** Never close an origin expiry alert just because the edge cert is fresh.

### 16.2. Kubernetes and `cert-manager`

Where clusters run **`cert-manager` CRDs**, inspect Certificate resources, `Ready` status, and renewal events:

~~~bash
# Run strictly on authorized clusters/namespaces
kubectl get certificate -n app-prod
kubectl describe certificate app-api -n app-prod

# Inspect ingress references without printing secret payloads
kubectl get ingress -n app-prod
~~~

**Note:** commands depend on cluster `cert-manager`, real resource/namespace names, and RBAC rights. Never scan unauthorized namespaces or print raw TLS Secret contents, especially **`tls.key`**.

Common drift points:

- **`Certificate Ready=True`** while ingress references a **different Secret**.
- Secret holds new cert yet ingress controller **failed to reload** or one replica holds old state.
- Cluster A updated while Cluster B/DR lagged behind.
- A **service mesh** rotates short-lived certs via a separate controller outside `cert-manager`.
- Public ingress cert is valid while **ingress → backend** mTLS identity expired.

### 16.3. Short-Lived Certificates

Workload identities often use very short-lived auto-rotated certificates. Thirty-day thresholds are meaningless here. Track **remaining lifetime vs. refresh cadence, rotation success rate, secret freshness, controller health, and workload auth errors**.

**Short-lived does not exempt inventory:** track CAs/trust domains, workload owners, refresh policies, and **blast radius if the issuing controller stalls**.

## 17. VPNs, 802.1X/EAP-TLS, and Wireless PKI

Network-layer expirations often stay invisible from the public Internet. Devices connect to Wi-Fi radios yet **fail authentication**; VPN gateways stay online while peers/users cannot build protected tunnels.

| System | Certificates to Manage | Failure Symptoms |
|---|---|---|
| **IPsec/IKEv2 VPN** | Peer/gateway certs and CA trust | Peer auth fails; SA setup/rekey breaks |
| **Remote-access VPN** | Server cert, optional client cert, CA chain | Clients distrust gateway; logins fail |
| **802.1X/EAP-TLS** | Device client certs, RADIUS server cert, CA trust | EAP auth denied; devices get no network access |
| **WPA2/WPA3-Enterprise** | RADIUS/EAP server identity, client certs if EAP-TLS | Auth drops or clients pop certificate warnings |
| **Network appliance HTTPS** | Management TLS certificate | Admin tools/APIs/automation fail verification |
| **Machine-to-machine mTLS** | Server/client workload certificates | Network reachable yet handshake/identity fails |

### Special Conditions in 802.1X

- Track not just **user device certs**, but also the **RADIUS server cert** checked by clients.
- Client certs may auto-renew via **MDM/autoenrollment** or internal PKI workflows.
- Long-offline devices **miss renewal cycles** and cannot authenticate to pull updates upon return.
- **CA trust rollovers** must reach representative fleets early—never wait until CA expiry.
- Provide **controlled onboarding/recovery paths** for expired-cert devices without opening internal Wi-Fi unauthenticated.

### Reconciling Identity and Access Control

Missing valid certs break authentication; **unexpired certs** can still belong to **revoked devices or offboarded users**. NAC and IAM must still evaluate device state, cert revocation, roles, access policies, and session lifetimes.

## 18. Intermediate CA, Root CA, and Trust Anchor Rollover

Inventory cannot ignore CAs. An expiring **Intermediate CA** breaks chain building across many services. Rotating a **root/trust anchor** affects numerous trust stores, devices, and clients.

~~~text
             Old Root CA       New Root CA
                  |                 |
        Old Intermediate      New Intermediate
                  |                 |
           Existing leaf      Replacement leaf
                  \                 /
                 Managed trust transition
                     + staged rollout
~~~

### CA Rollover Essentials

1. Monitor **CA `NotAfter`** independently with long lead times reflecting wide dependencies.
2. Map **dependent certs/apps**, trusting stores, and hard-to-update endpoints.
3. **Cross-signing and multiple paths** can cause clients to select differing chains; never extrapolate from one chain file.
4. Roots acting as **trust anchors** may follow distinct expiry semantics across clients compared to intermediates; root expiry does not guarantee uniform simultaneous client failures.
5. Test offline hardware, legacy firmware, HSMs, Java runtimes, and cloud services for compatibility.
6. Execute **distribute new trust → deploy new certs → measure client coverage → remove old trust** under formal change control.

### Risks of Premature or Delayed Trust Changes

- **Removing old root too early:** lagging clients suffer mass outages.
- **Retaining retired root too long:** prolongs exposure of obsolete keys/CAs.
- **Missing intermediate on server:** cache-warm clients pass while fresh clients fail.
- **Untested client groups:** public browsers pass while Java apps, RADIUS, or appliances fail.

**CA inventory must map dependencies to leaf certs and trust stores**, not just list one “Root `NotAfter`” row.

## 19. Revocation and Certificate Transparency Do Not Replace Inventory

**Expiration** differs from **revocation**:

- Certificates expire upon crossing their validity boundary.
- Certificates can be **revoked prior to `NotAfter`** due to key leaks, misissuance, or decommissioning.
- Clients enforce revocation differently across **CRL, OCSP, OCSP stapling**, or custom mechanisms.
- Single probes rarely capture full revocation behavior across environments.

**Certificate Transparency (CT)** supplements public TLS visibility by exposing certificates issued for monitored domains. However:

1. CT **is not a full catalog of your organization's private PKI**.
2. A certificate in CT **is not proof it is actively deployed**.
3. Not every SAN inside a logged certificate belongs to assets your team administers.
4. CT feeds, CA inventories, and live TLS probes serve **distinct roles** and must be correlated, not swapped.

For expiry detection, **`NotAfter` on the actively served certificate** is the authoritative signal for that TLS hop. CT and CA logs catch **unexpected/untracked issuance**, not which cert an endpoint serves live.

## 20. Distinguishing False Positives, False Negatives, and Visibility Gaps

| Situation | How It Misleads | How to Verify |
|---|---|---|
| **Retired** cert left in vault | Alerts on unused cert expiry | Check deployment bindings and confirm with owner |
| Probe omits SNI | Server returns expiring default cert | Probe with exact authorized hostname/SNI |
| Multi-POP/region CDN | Region A passes while Region B serves old cert | Reconcile provider APIs and multi-region authorized probes |
| Keystore holds multiple aliases | Reading expired alias app never uses | Verify runtime service binding |
| Cloud managed cert newly issued | Mistaken for complete renewal while listener holds old cert | Check served fingerprint per endpoint |
| Chain includes expiring intermediate | Confused with leaf expiry or vice versa | Inspect leaf vs. each CA cert |
| Differing client trust stores | One machine passes while another fails | Check trust chains across client classes |
| Unreachable service | Blindly reported as cert expired when handshake never ran | Classify `UNKNOWN` + check network telemetry |
| SSL inspection proxy serves own cert | Records proxy fingerprint instead of origin | Record vantage point and termination hop |
| Hourly-rotated short-lived cert | Constant “expiring soon” noise despite healthy automation | Alert on rotation SLA and controller/issuer health |

**False positives** erode operator trust, while **false negatives** trigger production outages. Never silence noise by ignoring wildcards or short-lived certs; refine **bindings, active states, lead times, and reconciliation**.

### Keep Two Evidence Types Separate

- **Certificate fact:** a specific fingerprint's `NotAfter` and Issuer.
- **Deployment fact:** at timestamp $T$ from source $S$, endpoint/SNI served that fingerprint.

Without the second fact, report only **“inventoried certificate expiring”**, never “users are actively served an expiring certificate.”

## 21. Designing Multi-Source Monitoring Pipelines

A continuous monitoring flow:

~~~text
        [CA / Cloud / Vault / OS / Kubernetes]
                           |
                     Collect metadata
                           |
               Normalize certificate facts
                           |
                  Match certificate ID
                           |
              Link service + owner + deployments
                           |
         +-----------------+------------------+
         |                                    |
   Check issued/stored age               Live TLS probes
   and renewal job status               (approved endpoints)
         |                                    |
         +-----------------+------------------+
                           |
                     Compare / Deduplicate
                           |
              Expiry + Drift + Visibility alerts
                           |
                 Owner notification / Ticket
                           |
                   Verified replacement
~~~

### Operational Requirements

- Collectors run with **least privilege** and never read private keys just to gather cert metadata.
- API, trust chain, endpoint, and owner records carry **timestamps and sources**.
- Alert on **stale observations** when probes fail or collectors stall.
- Cover **VPN/internal-DNS-only** services alongside public TLS.
- Map services to **business owners, on-call rotations, regions, trust domains, and policies**.
- Separate **inventory drift alerts** (served differs from desired) from **expiry alerts**.
- Respect **privacy**: client cert subjects can hold usernames/device IDs; minimize logged fields and control retention.

### Example Operational States

| State | Operational Meaning |
|---|---|
| **`HEALTHY_VERIFIED`** | Observed deployed, time-valid, and policy-compliant within test scope |
| **`EXPIRING`** | Active deployment inside lead-time alert window |
| **`EXPIRED`** | Active deployment verified past `NotAfter` |
| **`ROTATED_UNVERIFIED`** | New cert issued/deployed yet not confirmed across all serving points |
| **`DEPLOYMENT_DRIFT`** | Served fingerprint differs from desired/approved version |
| **`OBSERVATION_STALE`** | No fresh, trustworthy measurement available |
| **`RETIRED_CONFIRMED`** | Verified no longer tied to active services |
| **`INCONCLUSIVE`** | Conflicting or insufficient evidence |

**The end goal is not making every vault record “green,”** but ensuring legitimate connections authenticate accurately without lifecycle outages.

## 22. Runbook for Expiring or Expired Certificates

### Phase 1 — Triage

1. Confirm **certificate fingerprint, issuer, `NotAfter`**, observation data, and UTC time.
2. Identify **service, owner, criticality, endpoint, and SNI**.
3. Distinguish **actively served, vault-only, retired, or CA certificates**.
4. Check **renewal jobs, tickets, deployment states, and lagging nodes**.
5. Inspect user/API health and TLS handshake logs rather than assuming outage from a stray file's `NotAfter`.

### Phase 2 — Impact Assessment

- **Public edge:** multiple hostnames, regions, or POPs impacted?
- **Origin/private:** edge healthy yet proxy–origin or service mesh mTLS failing?
- **RADIUS/VPN:** which certificate blocks device/user auth?
- **CA/trust:** do many services depend on an expiring intermediate or root?
- **Client versions:** failures isolated to specific JVMs, mobile OSes, or legacy gear?
- **Standby:** do standby/DR nodes hold stale certs ready to fail during failover?

### Phase 3 — Approved Remediation

1. Pick the right renewal path (ACME, internal PKI, cloud managed, vendor).
2. Validate **SAN, chain, EKU, issuer, algorithms, and trust compatibility** on the new cert.
3. Generate and store private keys per secret-management policy; never pass keys in tickets.
4. Roll out safely via **canary/rolling/HA plans** where supported.
5. Verify reloads, listener/ingress bindings, routing, SNI, and DR sites.
6. On suspected key compromise, follow **revocation/incident response**; never roll back to a compromised key.

### Phase 4 — End-to-End Verification

- New certificate **actively served** at every committed termination point.
- Target clients verify hostname/trust chain and purpose.
- mTLS/802.1X/VPN auth and business transactions complete cleanly.
- No regressions on IPv4/IPv6, VPNs, origin/DR, or representative clients.
- Close alerts solely on **live deployment evidence**, not on clicking Renew.

### Phase 5 — Post-Incident Review

Document root cause, changes, detection/recovery times, owners/escalations, inventory gaps, automation fixes, and regression tests. When services lack owners or rely on manual renewals, fix **ownership/lifecycle processes** rather than merely renewing once more.

## 23. Case Study 1: CA Renewed Yet Standby Node Serves Old Certificate

**Hypothetical scenario:** Production API **`api.example.test`** spans two cloud regions with load balancing and failover. Certificate manager renewed the cert, showing issuance SUCCESS on the CA dashboard. Later, traffic fails over and API clients report authentication errors.

### Initial Evidence (Hypothetical)

~~~text
Service:               api.example.test
Primary region:        region-a
Standby region:        region-b
CA renewal job:        SUCCESS
New cert fingerprint:  FP_NEW_EXAMPLE
Old cert fingerprint:  FP_OLD_EXAMPLE
Old NotAfter:          2026-11-28T03:00:00Z
Region-a served cert:  FP_NEW_EXAMPLE
Region-b served cert:  FP_OLD_EXAMPLE
Incident symptom:      TLS handshakes fail after failover
Business impact:       API timeouts / TLS errors spike
~~~

**This illustrates the “renewed but not fully deployed” failure mode** and does not describe a live system.

### Hypotheses to Test

1. Secret updated in region A, yet **replication/cert binding in region B lagged**.
2. Gateway B received the secret yet **its process never reloaded**.
3. A listener/SNI entry in B still points to the old certificate alias.
4. A subset of partner clients holds differing trust stores unrelated to expiry.
5. DNS/traffic steering shifted requests to an unmonitored endpoint.

### Verification Chain

1. Record timestamps, full TLS errors, IPs/regions/POPs, and SNI for failing calls.
2. Inspect leaf fingerprint and `NotAfter` **actually served** by each endpoint.
3. Reconcile certificate manager, secret stores, and listener/ingress configs against live served certs.
4. Review rollout logs, reloads, and HA/failover events.
5. Deploy the new cert to node B via approved change control; test both handshakes and API calls.
6. Re-verify region A/B, all hostnames, and fallback paths post-fix.
7. Update monitoring to track **per-deployment/node served state**, not just CA issuance.

**Verified conclusion:** API outages can strike when a **standby node continues serving an expired certificate** despite CA renewal success. Systematic prevention tracks **every serving point** and automates rollout/owner verification.

## 24. Case Study 2: Wi-Fi Devices Fail Auth After Holidays

**Hypothetical scenario:** Employees return from an extended break. One batch of MDM-managed laptops fails to connect to the EAP-TLS corporate SSID while others succeed. RADIUS servers, Wi-Fi radios, and DHCP show no broad outages.

### Hypotheses to Separate

- Client certificates **expired while laptops sat offline**, missing autoenrollment.
- RADIUS server certificate rotated while **those laptops lacked the updated CA trust store**.
- MDM profile points to the wrong certificate alias/identity after a config push.
- Device clocks/NTP drifted badly.
- NAC/802.1X policy revoked authorization for that user/device group.
- Radio/roaming or DNS/routing issues disguised as auth failures.

### Remediation Workflow

1. Pull exact EAP/RADIUS error codes and timestamps rather than guessing from “Wi-Fi broken.”
2. Inspect cert metadata on **client devices and RADIUS servers**, checking issuer, EKU, `NotAfter`, and trust.
3. Check autoenrollment/MDM jobs, offline history, and cert lifecycle logs.
4. Confirm devices remain managed and users remain authorized.
5. Re-issue/recover certs via an **approved onboarding path**, never disabling enterprise 802.1X auth.
6. Verify network attachment, VLAN assignment, DNS, and app access once certs validate.

**Lesson:** Certificate inventory must cover **client-side certificates**, not only web servers; design recovery paths for devices unable to join the network to renew themselves.

## 25. Safe Lab Exercise: Triaging Expiries from Synthetic Data

This exercise uses a **synthetic table** requiring no network scans, real CA requests, or private key access. Assumed assessment time: **2026-12-01 00:00:00 UTC**.

| ID | Asset | NotAfter (UTC) | Status | Observed/Deployment | Question |
|---|---|---|---|---|---|
| **CERT-A** | Public API edge | 2026-12-06 00:00 | Active | Served fingerprint verified today | What priority? |
| **CERT-B** | Legacy staging site | 2026-12-03 00:00 | Retired (unconfirmed) | No probes for 40 days | Safe to auto-close? |
| **CERT-C** | Issuing CA for VPN/Wi-Fi | 2027-01-10 00:00 | Active | Many dependent clients | Appropriate lead time? |
| **CERT-D** | Cloud managed API | 2026-12-20 00:00 | Active | CA shows new; DR node unverified | Close renewal yet? |
| **CERT-E** | mTLS client workload | 2026-12-01 02:00 | Active, short-lived | Controller rotates hourly; latest log delayed | Alert criteria? |
| **CERT-F** | Internal API origin | 2026-11-30 00:00 | Active | Edge→origin handshake errors | Immediate checks? |

### Tasks

1. Classify each case using **`EXPIRED` / `EXPIRING` / `OBSERVATION_STALE` / `ROTATED_UNVERIFIED` / `INCONCLUSIVE`** as appropriate; cases may carry multiple signals.
2. Prioritize by **criticality, blast radius, and time-to-fix**, not expiry date alone.
3. Draft **one alert** for CERT-A containing owner, endpoint, fingerprint, `NotAfter`, and next action.
4. For CERT-B, what evidence justifies marking **`RETIRED_CONFIRMED`**?
5. For CERT-C, why must CA rollover start earlier than a normal server leaf?
6. For CERT-D, which sources prove the DR node serves the new cert?
7. For CERT-E, why is a 30-day alert useless? How should controller/rotation health be measured?
8. For CERT-F, when can you conclude expiry caused the outage vs. **`INCONCLUSIVE`**?

### Sample Lab Report Template

~~~text
Exercise / Incident ID: PKI-EXPIRY-01
Assessment time UTC:   [timestamp]
Certificate ID:        [fingerprint + issuer/serial]
Service / criticality: [service, owner, role]
NotBefore / NotAfter:  [UTC]
Lifecycle status:      [active / retired / unknown]
Deployment points:     [hostname/port/SNI/node/region]
Last observed:         [timestamp + collection source]
Currently served:      [fingerprint or not verified]
Renewal state:         [issued/stored/deployed/verified]
User/application:      [success/error]
Assessment:            [PASS/FAIL/INCONCLUSIVE]
Next action / owner:    [responsible person/team]
Evidence:              [approved metadata, not private keys]
~~~

### Exercise Completion Criteria

Learners need not “guess one magic answer” when evidence is missing; demonstrate knowing **when to label `UNKNOWN`/`INCONCLUSIVE`**, what evidence to request before blocking/changing configs, and explaining **why identical expiry dates yield different risk tiers**.

## 26. Inventory and Alerting System Test Matrix

| Test ID | Scenario | Expectation |
|---|---|---|
| **PKI-01** | Active cert enters warning lead window | Alert routes to right service/owner without dropping |
| **PKI-02** | Expired cert actively served by endpoint | High-severity escalation per impact with endpoint evidence |
| **PKI-03** | Confirmed-retired certificate | Suppresses production outage alerts while keeping audit history |
| **PKI-04** | New Secret provisioned yet listener un-reloaded | Remains open as `DEPLOYED_NOT_VERIFIED`/drift |
| **PKI-05** | One CDN/DR node holds stale cert | Alert pinpoints exact node and mismatched fingerprint |
| **PKI-06** | Endpoint requires SNI | Probe sends right hostname, avoiding default cert traps |
| **PKI-07** | Host serves IPv4 and IPv6 | Coverage validates both supported address families |
| **PKI-08** | mTLS requires client cert | Probe failure categorized accurately, not mislabeled expired leaf |
| **PKI-09** | JVM/Windows trust stores differ | Clearly reports client trust basis and per-group outcomes |
| **PKI-10** | Issuing CA/intermediate nearing expiry | Dedicated CA alert lists dependent services |
| **PKI-11** | Renewal job fails with time remaining | Logs automation failure so owners fix ahead of expiry |
| **PKI-12** | Short-lived workload rotation | Uses lifetime-appropriate alerts; detects stalled controller |
| **PKI-13** | Collector loses API read permissions | Raises visibility gap alert instead of false expiry |
| **PKI-14** | Offline device's 802.1X client cert expires | Detection and compliant onboarding recovery workflow exist |
| **PKI-15** | Cert fingerprint changes while SAN/service stay constant | Inventory maintains service/deployment continuity |
| **PKI-16** | Production cert rotation | All target endpoints verified serving new cert without SLO drop |
| **PKI-17** | Cert revoked prior to `NotAfter` | Not labeled `VALID_FOR_NOW` from date alone |
| **PKI-18** | Handshake fails on DNS/firewall | Labeled `INCONCLUSIVE`/`NETWORK_FAILURE`, not `EXPIRED` |
| **PKI-19** | Owner transfers teams or leaves | Alerts escalate rather than rotting in an unowned inbox |
| **PKI-20** | Approved CA trust rollover | Representative clients and failover paths continue validating cleanly |

**Test only on authorized systems**, preferring staging/labs with synthetic certs for expired or untrusted cases. Never plant expired certs in production, yank roots off live user devices, or force unscheduled failovers.

## 27. Common Mistakes

| Mistake | Why It Creates Risk | Right Practice |
|---|---|---|
| Looking only at CA-issued certs | Old cert may still sit on LB/edge | Reconcile issued–stored–deployed–observed |
| Scanning only public HTTPS | Misses mTLS, VPN, Wi-Fi, RADIUS, origins, DR | Inventory via assets + service owners |
| Treating one hostname as one fixed cert | SNI, CDN POPs, nodes, and regions diverge | Store many-to-many deployment bindings |
| Using CN instead of SAN for hostnames | Modern hostname checks rely on SAN | Read SANs and use standard verifiers |
| Assuming unexpired `NotAfter` means safe TLS | Chain, EKU, revocation, or hostname may still fail | Separate expiry from full TLS posture |
| Counting days in inconsistent local timezones | Alerts drift near expiration boundaries | Standardize on UTC timestamps |
| Setting 30-day alerts for every certificate | Short-lived/multi-year/manual flows differ vastly | Tune thresholds by rotation/lead-time/risk |
| Closing alerts on renewal job `SUCCESS` | Rollout or process reload may be incomplete | Verify live served fingerprints |
| Skipping standby nodes | Failover activates expired standby cert | Test HA, DR, and all regions |
| Assuming keystore presence equals active usage | App may read another alias/binding | Check runtime configs and live endpoints |
| Ignoring intermediate/root CAs | Lost CA trust breaks many services at once | Map CA dependencies and plan rollovers |
| Treating public server cert as user identity | TLS server cert never authenticates end-users | Enforce separate IAM/authorization |
| Disabling cert checks to dodge outages | Strips server auth and enables MITM | Fix chains/identities/trust properly |
| Storing private keys in inventory | Exposes sensitive secrets | Store metadata and secret references only |
| Reporting `expired` on probe timeouts | DNS/firewall/VPN may be broken | Mark `UNKNOWN` and inspect network layers |
| Treating CT as complete PKI catalog | CT misses private PKIs and undeployed certs | Correlate multiple data sources |
| Sharing one cert across many devices | Prevents per-device revocation/attribution | Issue per-device/workload identities where feasible |
| Lacking owners/escalations | Early alerts go un-acted upon | Assign clear accountability and SLAs |
| Rolling back to compromised keys | Restores uptime while reopening severe risk | Rotate safely and trigger incident response |
| Skipping DENY test cases | Fixes may accidentally widen access/mTLS trust | Test both allow and must-deny flows |

## 28. Self-Check Questions

1. Why is successful CA issuance insufficient to prove a website serves the new certificate?
2. Contrast **issued, stored, deployed, and observed/served** using a two-region CDN example.
3. Which minimum X.509 fields identify the exact certificate version and whether expiry is near?
4. Why does **SAN** matter more than Subject CN in modern HTTPS name validation?
5. What do **Not Before** and **Not After** mean, and why standardize on UTC?
6. How do fingerprint, serial, issuer, and keystore alias differ?
7. Why can a certificate with a distant `NotAfter` still be rejected by clients?
8. How do you use **`openssl x509 -checkend`** and handle tool/file errors to avoid false expiry alerts?
9. Why pass the right **`-servername`** to **`openssl s_client`**?
10. Why can a different node/CDN POP return an old cert for the exact same DNS hostname?
11. Which inventory sources complement public TLS scans to cover **mTLS, EAP-TLS, and VPNs**?
12. In **Windows Certificate Store** or **Java keystores**, why doesn't a certificate's presence prove the app uses it?
13. Why does an expiring intermediate CA usually demand longer lead times and dependency mapping than an ordinary leaf?
14. Do all clients treat an expired root CA trust anchor identically to an expired intermediate CA?
15. What does Certificate Transparency help detect, and what can it not confirm?
16. For hourly-rotated short-lived certs, which metrics replace a 30-day threshold?
17. Why might a Wi-Fi EAP-TLS client returning from a long vacation lose network access despite healthy SSIDs and RADIUS?
18. If certificate manager reports `SUCCESS` yet ingress hasn't reloaded, what alert state should show?
19. Which steps diagnose a handshake failure without assuming certificate expiration?
20. After renewing a production API certificate, how do you verify both **authorized and unauthorized clients**?
21. Design an alert containing certificate identity, owner, endpoint, last observed, lead time, and next action.
22. After fixing region A's certificate, what evidence proves DR region B is safe?
23. Upon private-key compromise, why avoid simply renewing with the same process without running incident response?
24. In the synthetic lab exercise, why might CERT-B be a false positive while CERT-F demands urgent action?

## 29. Key Takeaways

**Certificate inventory tracks relationships among certificates, PKIs, assets, deployment points, and accountable owners over time.** Seeing an unexpired cert in the CA or secret store is never enough: reconcile **issued, stored, deployed, and observed** states across CDNs, origins, ingresses, load balancers, VPN gateways, 802.1X, service meshes, and DR paths. Essential fields include **SAN, issuer, fingerprint/serial, `NotBefore`/`NotAfter` in UTC, trust policy, lifecycle state, service owner, and served fingerprint**.

**Expiring certificate detection only pays off when it drives action before users feel impact.** Base thresholds on **criticality, blast radius, issue–deploy–test lead times, automation reliability, and telemetry freshness**—CAs/roots, short-lived workloads, and manual appliances cannot share one static rule. Alerts must name owners, evidence sources, endpoints, observation times, renewal plans, and escalations; **never close on CA `SUCCESS`** until every target listener is verified live.

Authorized verification with **OpenSSL, PowerShell, `keytool`, cloud/Kubernetes APIs, and live TLS probes** strengthens inventory without touching private keys or scanning out-of-scope networks. After changes, confirm **hostname/trust, mTLS/VPN/EAP-TLS, business transactions, failover paths, and authorization policies**. Final reports must clearly separate **observed, unverified, and recovered**, because **certificate lifecycle management is simultaneously a security and availability discipline**.
