# Detecting Data Exfiltration Over HTTPS

**Data exfiltration over HTTPS** is the act of moving data from a system to an unauthorized destination over HTTPS connections, or abusing a legitimate HTTPS service to transfer data beyond authorized scope. HTTPS protects confidentiality and integrity **on the transport channel** between TLS peers, yet **does not determine whether the sender is authorized to transfer that data**. Thus, a connection to **TCP 443**, a successful TLS handshake, and a valid certificate **do not mean that data flow is lawful or authorized**.

For example, a finance application periodically sends approved reports to a partner storage system; large upload traffic may be completely normal. Conversely, an anomalous process on an employee laptop reading bulk customer records and pushing them to a personal cloud storage account over HTTPS may indicate a data-leakage incident. Both cases use the same secure protocol; the difference lies in **the principal, the data, the recipient, the purpose, the timing, the permissions, and behavioral evidence**.

In the **Egress Controls and Data Loss Prevention** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson combines knowledge of firewalls/egress gateways, proxies, TLS/PKI, DNS, IDS/IPS, network segmentation, cloud, containers, and Zero Trust. The objective is to design **multi-signal detection**, evidence-based investigation, and loss reduction while protecting business operations and user privacy.

> **Core principle:** **You cannot see HTTPS content from pure flow logs**; at the same time, **you do not need and should not decrypt all HTTPS** to achieve detection value. Combine network metadata, process/user identity, data resource information, destination policies, upload events, and telemetry from authorized observation points.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **legitimate HTTPS uploads, out-of-policy sharing, data exfiltration, backup/sync**, and unauthorized data access.
2. Understand fields commonly observable from **NetFlow/IPFIX, firewalls, DNS, TLS, SWG/forward proxies, endpoint EDR, DLP, and cloud audit logs**.
3. Explain how **TLS 1.2/1.3, SNI, ECH, HTTP/2, and HTTP/3/QUIC** change visibility into hostnames, request paths, payloads, and byte counts.
4. Design an **egress inventory** covering users, devices, workloads, processes, destinations, accounts/tenants, data classifications, and policy decisions.
5. Build **baselines by role/app/time window** and detect anomalies using multiple signals, avoiding reliance on a single hard volume threshold.
6. Identify risks from **personal cloud storage, file-sharing, API uploads, service accounts, and abused legitimate HTTPS channels**.
7. Evaluate **TLS inspection** based on legal, privacy, certificate, compatibility, and access-control factors rather than decrypting all traffic by default.
8. Analyze **egress-control bypass paths**: direct IPs, alternate proxies, IPv6, QUIC, unapproved DoH, cloud NAT, Kubernetes, and hybrid routes.
9. Write **bounded policy models, correlation/risk-scoring rules, synthetic logs, and illustrative queries**.
10. Perform **triage, containment, affected data/account verification, investigation, and recovery**, alongside safe test suites that do not transmit real sensitive data.

## 2. What is data exfiltration in an egress context?

**Egress** is traffic traveling **from a protected zone to a zone/service outside it**. In an enterprise, "outside" may be the Internet, a personal SaaS tenant, another cloud account, a partner network, a less trusted internal segment, or an unapproved repository.

**Data exfiltration** focuses on data moving to an unauthorized recipient; it does not require an exotic protocol. HTTPS is commonly chosen for legitimate operations, so **detection must rely on context** rather than treating every upload as a threat.

### 2.1. Scenarios to separate

| Scenario | Example | Initial assessment |
|---|---|---|
| **Legitimate data transfer** | ERP sends invoices to an approved vendor API | Valid if identity, scope, and data match |
| **Backup/replication** | Encrypted database backup to a corporate bucket | High volume yet has owner, schedule, and right account |
| **Out-of-policy sharing** | Employee uploads internal draft to personal cloud for convenience | Policy violation; does not yet prove malicious intent |
| **Compromised account/session** | Stolen access token used to export data via API | Needs verification of account takeover and data access |
| **Compromised endpoint** | Non-standard process reads many files and uploads via HTTPS | Suspicious; requires endpoint/process evidence |
| **Misconfigured workload** | Service pushes logs containing PII to an analytics vendor | Possibly accidental exposure; still needs remediation |
| **Unauthorized cross-tenant transfer** | Workload pushes data to another cloud account | Inspect IAM, tenant, and storage audits |
| **Valid test/telemetry** | Synthetic upload for DLP testing | Valid if within authorized schedule/scope |

**A non-compliant action does not by itself prove crime or user intent.** The SOC must separate **events, signal confidence, impact, and hypotheses** before assigning labels.

### 2.2. Which data matters?

- Personal data, customer records, and HR files.
- Confidential business documents, contracts, financials.
- Source code, system designs, internal configurations.
- Credentials, API keys, tokens, private keys, and secrets.
- Healthcare/payment data subject to relevant regulations.
- Database exports, log archives, customer snapshots.
- Research data, intellectual property, and unpublished documents.

Maintain a **data inventory, classification labels, owners, retention, processing regions, and approved data export points**. Without knowing which data is sensitive, a detector seeing only network bytes struggles to prioritize.

### 2.3. Data transfer and data access are two distinct events

A user can **read 10,000 records** from a database without uploading them to the Internet; a 300 MB upload might contain a public marketing video. To assess suspected exfiltration, cross-reference **source data access/export** with **network/upload destination** and the principal's permissions.

### 2.4. Misconceptions to avoid

- **TLS 443 = legitimate**: false; TLS encrypts the channel without checking business authorization.
- **High bytes_out = exfiltration**: false without baselines and context.
- **Destination IP belongs to a reputable cloud provider = safe**: could be a personal account on the same platform.
- **No DLP alert = no leak**: DLP may lack visibility or fail to inspect encrypted data.
- **Unfamiliar domain = malicious**: could be a CDN, update, new SaaS, or test system.

## 3. Threat model: sources, destinations, and trust boundaries

A scenario usually has three questions:

1. **Where does data originate?** Employee endpoint, application server, container, database, or cloud storage.
2. **Who/what initiates the action?** User, process, workload identity, service account, automation, or a compromised session.
3. **Which recipient receives the data?** Approved or unapproved SaaS tenant/account, external API, private/public endpoint, or cloud bucket.

### 3.1. Typical defensive flow

~~~mermaid
flowchart LR
    D[("Sensitive data / database")] -->|"Read/export event"| APP["User, app, or workload"]
    APP -->|"HTTPS egress"| EDGE["SWG/Proxy/Firewall/Egress gateway"]
    EDGE -->|"TLS/QUIC network flow"| DEST["External HTTPS destination"]
    APP -. "Process, identity, device telemetry" .-> SOC["Correlation / SIEM / DLP"]
    D -. "DB/object/storage audit" .-> SOC
    EDGE -. "Request/flow/policy metadata" .-> SOC
    DEST -. "SaaS/tenant API audit if available" .-> SOC
    SOC --> TRIAGE{"Authorized transfer?"}
    TRIAGE -->|"Sufficient evidence"| VALID["Preserve operations and baseline"]
    TRIAGE -->|"Credible suspicion"| IR["Triage, contain, validate impact"]
~~~

### 3.2. Different trust boundaries

| Boundary | Available enforcement points | Typically observable data |
|---|---|---|
| User endpoint → Internet | EDR, device DLP, SWG, endpoint firewall | Process, file operations, user identity, uploads |
| Office → Internet | Firewall, proxy, DNS resolver | NAT/source IP, destination, TLS metadata, policy |
| Workload/VPC → Internet | Cloud egress firewall, NAT, proxy | Workload/IP/port, DNS, and egress flows |
| Kubernetes Pod → external | NetworkPolicy/CNI, egress gateway/proxy | Pod/namespace, destination, policy verdict |
| SaaS tenant → external sharing | SaaS audit/DLP/CASB via API | Owner, sharing action, target tenant/account |
| Database → app/export | DB audit, data access monitoring | Principal, operation, record scope, and time |

**A firewall at the Internet gateway does not automatically know which database records were read**, and a database audit log does not automatically know which cloud account received an exported file. Correlation and ID governance across boundaries are required.

### 3.3. Scope of users and systems

The threat model should cover:

- Employees in the office, remote via VPN/ZTNA, and BYOD devices.
- Privileged administrators, service desks, and contractors.
- Servers/workloads, CI/CD jobs, Kubernetes Pods, cloud functions.
- SaaS apps, cloud object storage, private endpoints, external partners.
- IPv4/IPv6 paths, HTTP proxies, HTTP/3/QUIC, direct outbound, backup/DR.

Do not inspect only a laptop using HTTPS when the real system includes **NAT gateways, SaaS-to-SaaS transfers, and workload egress** unseen by the employee gateway.

## 4. What does HTTPS/TLS actually hide and reveal?

**HTTPS** is HTTP running over an appropriate secure channel, typically **TLS**; HTTP/3 uses **QUIC** integrating TLS 1.3-based protection. Monitoring layers have differing visibility depending on placement, protocol, configuration, and decryption authority.

### 4.1. Cannot be inferred from port

- **TCP 443** usually serves HTTPS yet can carry other protocols.
- **UDP 443** is often tied to HTTP/3/QUIC yet also carries other traffic.
- HTTPS can run on **non-443 ports**.
- Clients can connect directly by IP or via proxy/PrivateLink per policy.

**Port 443 does not prove protocol, principal, or data purpose.**

### 4.2. Visibility matrix

| Field/information | Uninspected network flow | TLS-aware sensor | Terminating/inspecting proxy | Endpoint/app audit |
|---|---|---|---|---|
| Source/destination IP, port, protocol | Usually present at capture point | Yes | Yes on proxied paths | May be available |
| Total bytes/packets, duration | Yes, per flow collector capability | Yes | Yes | Can link to process |
| Pre-connection DNS query | Not automatic | Needs DNS telemetry correlation | May have proxy DNS | May know hostname |
| TLS version/certificate metadata | Partial, TLS-dependent | Can observe selected fields | Visible on proxy's TLS session | App may know TLS state |
| SNI hostname | Visible if unhidden | Visible if not hidden by ECH | Available when proxy is TLS endpoint | App knows requested target |
| HTTP Host, URL/path, method | **No** from ciphertext | **No** without terminating/decrypting | Available when proxy decrypts properly | Available if HTTP layer logged |
| Upload payload/file content | **No** | **No** | Visible only when proxy decrypts, policy permits, and protocol supported | Possible via endpoint DLP/file events |
| User/tenant/cloud account | Not directly inferred from IP | Not directly inferred from TLS | Possible via auth proxy/SaaS APIs | Possible via IdP/EDR/SaaS audits |
| Data type/classification | Cannot be certain from bytes | Cannot be certain from handshake | DLP classifier when content visible | Data labels/source audits |

**Seeing a hostname does not mean seeing the upload content; seeing upload content does not mean knowing whether the user is authorized to share it.**

### 4.3. TLS 1.3 and certificate visibility

In TLS 1.3, much of the handshake after ServerHello, including the **server certificate**, is encrypted. A passive sensor lacking keys and not terminating TLS **cannot by default read the server certificate** as in some TLS 1.2 scenarios. Claims that "IDS always sees the server's HTTPS certificate" are inaccurate without specifying version and observation point.

### 4.4. Server Name Indication and Encrypted ClientHello

**SNI** can supply the target hostname in ClientHello when unencrypted. **Encrypted ClientHello (ECH)**, when supported and used by client/server, reduces passive observers' visibility into the real target name. Observing an outer SNI or public name **does not prove it is the final application hostname**.

### 4.5. Connection encryption does not eliminate all metadata

Even without seeing URLs/payloads, an authorized monitoring system can collect **source identity, flow size, directionality, timing, connection counts, destination addresses, approved resolver lookups, endpoint process events, and SaaS account audits**. These signals do not guarantee content identification, yet create investigable suspicion when correlated.

## 5. TLS fingerprints, SNI, JA3/JA4, and inference limits

Some sensors use **TLS/QUIC fingerprinting** or client handshake fields to group client stacks. Fingerprint names like **JA3/JA4** appear in various tools, though algorithms, fields, observability, hashing policies, and version support **vary by implementation**.

### 5.1. When fingerprints are useful

- An anomalous process uses a TLS stack differing from the enterprise app baseline.
- A spike in clients exhibiting handshake behavior never seen from an endpoint group.
- Correlation with **process identity, destination risk, EDR detections, and data-access events**.
- Distinguishing new activity from historically known sync behavior in a specific environment.

### 5.2. Why fingerprints alone are insufficient proof

Many legitimate applications share the same TLS library. Browser/OS updates alter fingerprints; middleware/proxies generate their own fingerprints on behalf of clients; privacy features and QUIC change visibility. **A fingerprint match neither confirms malware nor proves a file was sent.**

### 5.3. SNI/domain reputation can be wrong

- Cloud CDNs/shared hosting share IPs and certificates across many parties.
- Newly observed domains are not inherently malicious.
- Legitimate services can host **personal tenants or unapproved storage accounts**.
- Domain reputation feeds have false positives, stale entries, and coverage gaps.
- When ECH is active, observers do not necessarily know the true target hostname.

**Use domain reputation as a supporting signal**, never as the sole basis for locking accounts, accusing users, or classifying incidents.

### 5.4. TLS session reuse and HTTP/2 multiplexing

One HTTPS/TLS connection can carry **multiple requests/streams**, especially with HTTP/2; HTTP/3 also supports multiplexed streams. Hence **"one large flow" does not automatically equal "one file upload."** Client-side connection pooling, proxy aggregation, and long-lived streams change what connection counts mean.

### 5.5. Summary of observation limits

**Can infer:** which flows show unusually high upload bytes, from which process/user if correlated telemetry exists, to which endpoints, and near when specific data was read.

**Cannot confirm from passive TLS alone:** filename, record contents, target cloud tenant, HTTP method/path, or user intent. Drawing conclusions requires authorized observation sources or business evidence.

## 6. Architecture for egress observation and control

An effective detection system should never rely on a single sensor. You must know whether **traffic actually traverses that sensor**.

### 6.1. Reference architecture

~~~mermaid
flowchart TB
    subgraph INTERNAL["Protected environment"]
        EP["Managed endpoint + EDR/DLP"]
        APP["Application server / Kubernetes workload"]
        DB[("DB / Classified data")]
        DB -->|"Data access/export audit"| APP
    end
    EP -->|"HTTPS egress"| PROXY["Approved SWG / Forward proxy"]
    APP -->|"HTTPS egress"| EG["Cloud/K8s egress gateway"]
    PROXY --> FW["Egress firewall / NAT"]
    EG --> FW
    FW --> EXT["External SaaS / API / storage"]
    DNS["Managed DNS resolver"] -. "Name queries" .-> PROXY
    DNS -. "Name queries" .-> EG
    EP -. "Process + file activity" .-> CORR["SIEM / DLP correlation"]
    PROXY -. "HTTP, TLS, user, policy metadata" .-> CORR
    EG -. "Workload + flow data" .-> CORR
    FW -. "Allow/deny flows + NAT" .-> CORR
    DB -. "Object/SQL audit" .-> CORR
    EXT -. "SaaS API audit if available" .-> CORR
    CORR --> SOC["SOC triage & authorized containment"]
~~~

The diagram is conceptual and does not mandate all traffic pass through a decrypting proxy. **Management paths, TLS-inspection-exempt apps, private endpoints, cloud SaaS-to-SaaS, and agentless servers** may have separate telemetry. Always maintain **coverage inventories and negative tests**.

### 6.2. Four observation tiers

| Tier | Sources | Core capabilities | Blind spots |
|---|---|---|---|
| **L3/L4** | Firewall/NetFlow/IPFIX/cloud flows | Destination IP, port, bytes, duration, allow/deny | HTTP body, account, file contents |
| **TLS/session** | TLS-aware gateway, IDS, proxy handshake | TLS metadata, SNI if visible, handshake errors | Payload if uninspected |
| **L7/proxy/SaaS** | SWG, forward proxy, CASB/SaaS audit | HTTP method/URL/category, user/account, DLP when visible | Direct bypasses, opaque E2EE, API gaps |
| **Endpoint/data** | EDR, endpoint DLP, file/DB/storage audits | Process, file label, export and read activity | Unmanaged devices, SaaS server-side transfers, missing logs |

**Higher tiers are not automatically better in every context.** For example, endpoint DLP can see a file being sent without decrypting TLS at the gateway; SaaS audits can show the target tenant yet miss data originating from an unmanaged client.

### 6.3. Separating detection and prevention

- **Detection:** generate an alert or case based on sufficiently confident signals.
- **Prevention:** block uploads, require user justification, quarantine sessions, adjust policies, revoke tokens, or isolate devices under approved conditions.
- **Containment:** respond to an ongoing incident; strength depends on risk and business impact.

**Not every alert should automatically sever connections.** A large backup can resemble exfiltration; lower-risk classes may use alert-only, user coaching, or justification prompts, whereas highly sensitive data pushed to an unapproved tenant may warrant immediate policy blocking.

## 7. NetFlow, IPFIX, firewall, and NAT logs

**Flow telemetry** reports traffic sessions, typically in aggregated form. An example record may look like:

~~~json
{
  "event_type": "synthetic_network_flow",
  "time_start": "2026-11-28T10:00:00+07:00",
  "time_end": "2026-11-28T10:02:10+07:00",
  "source_ip": "10.60.14.25",
  "source_port": 51432,
  "destination_ip": "203.0.113.42",
  "destination_port": 443,
  "ip_protocol": "TCP",
  "bytes_client_to_server": 188743680,
  "bytes_server_to_client": 1048576,
  "action": "allow",
  "sensor_zone": "corporate-egress-lab",
  "synthetic": true
}
~~~

**203.0.113.42** belongs to a documentation address block, not a real external endpoint. The byte counts above illustrate **data direction**, without yet proving it was a sensitive file or a completed HTTP upload.

### 7.1. Directionality matters more than total bytes

A flow totaling 500 MB does not tell upload from download if only one combined byte field is recorded. Normalize:

- **Client → server bytes** and **server → client bytes** when reliably supplied by the sensor.
- Source/destination by session initiator, avoiding post-NAT confusion.
- TCP/UDP and connection lifecycle.
- Flow counts and aggregate sizes by user/device/app.
- Sampling rates/flow timeouts to understand accuracy.

**Do not equate "egress bytes" at a firewall with "application upload bytes"**: retransmissions, TLS overhead, proxies, or differing direction counters can skew numbers.

### 7.2. NAT correlation

Multiple users can share one public NAT IP. Alerting solely on the NAT IP hides the actual principal:

~~~text
Original source:     endpoint-042 / 10.60.14.25:51432
Translated source:   public-nat-lab:62011
Destination:         203.0.113.42:443
Correlation:         NAT table + EDR device + IdP user session
~~~

Correlation must use **timestamps, port mappings, zones, and synchronized clocks**; never infer one public IP equals one user. If NAT records expire, document the evidence limitation clearly.

### 7.3. Cloud flow logs and sampling

Cloud flow logs may **aggregate records**, expose differing fields/intervals, or report only accept/reject at the observation point. Some flow logs do not represent every packet or direction. Read your platform's schema and never treat `sum(bytes)` as exact content bytes leaving the organization.

### 7.4. Incorporating firewall deny logs

A deny event shows egress policy blocked a connection to an unapproved target. However:

- Deny does not prove whether data was transferred earlier.
- Allow does not prove data exfiltration occurred.
- Absence of records can stem from flows bypassing sensors, sampling, or disabled logging.

Investigations must ask **where the request reached** and whether telemetry exists at each hop.

## 8. DNS telemetry and domain intelligence

DNS logs link **queried hostnames, query sources, record types, response codes, timestamps, and resolvers**. This is a valuable egress monitoring signal, though not proof of an upload.

### 8.1. Signals to inspect

| DNS signal | Initial hypothesis | What to verify |
|---|---|---|
| New destination domain for user/process | New app or anomalous connection | App inventory, endpoint process, owner |
| DNS query to personal cloud storage | Potential out-of-policy sharing | Tenant/account, upload action, policy |
| Bad domain reputation with reliable evidence | Possible malicious infrastructure | Feed quality, DNS answers, actual connection |
| Sharp query volume increase | Retry loop, ndots/search, or anomaly | Baseline, resolver errors, app changes |
| Unusual DNS query without connection | Lookup-only, blocked connection, or cache | Network flows and app telemetry |
| No DNS query yet flow to IP | Cache, direct-IP, proxy DNS, DoH, or logging gap | Process/proxy path and source coverage |

### 8.2. DNS does not authenticate HTTP destinations

An HTTPS request can go through a proxy where hostnames are resolved **on the proxy side**, not on the client. CDNs/shared IPs and caches also exist. Therefore, **"client did not query DNS for domain X" does not prove client did not access X**.

### 8.3. DNS over HTTPS/DoT

If an app uses **DoH or DoT** with an external resolver, corporate DNS logs may not see queried names. Review **policies on approved resolvers, endpoint agent/proxy behavior, and egress destinations**, without treating all DoH as an attack: encrypted DNS can be a valid privacy choice when sanctioned.

### 8.4. Domain risk is not tenant risk

Major cloud storage platforms use one domain for many customers. **Allowing the provider's domain** does not distinguish an **enterprise tenant** from a **personal account**. Separating them requires data from **CASB/SaaS APIs, account/tenant identifiers, proxy-integrated identity, or endpoint DLP** where supported.

### 8.5. Do not expose information in domain names

Query names can contain internal names, projects, hosts, or personal data. DNS logs must have appropriate **RBAC/retention/redaction**, and application designs must strictly avoid embedding secrets inside hostnames.

## 9. Forward proxy, SWG, and HTTP request telemetry

A **Secure Web Gateway (SWG)** or **forward proxy** can supply access logs tied to users/devices, URL categories, HTTP methods, response statuses, bytes, and policy decisions, **only for flows it actually manages** and at the permitted observation level.

### 9.1. HTTPS proxies using CONNECT

A proxy may receive **HTTP CONNECT** to establish a tunnel to a hostname/port. If it only tunnels without decrypting inner TLS, the proxy knows the **CONNECT target, connection, and byte counts**, yet **does not necessarily know the inner HTTP POST/path/body**.

### 9.2. Proxies terminating/decrypting TLS

When a proxy is an authorized TLS endpoint handling content per policy, it can observe **HTTP methods, URLs/paths, MIME/content types, and upload request bodies** within technical and legal bounds. This can feed DLP classifiers and allow/block decisions.

However, note:

- HTTP POST/PUT/PATCH commonly transfer data, yet **not every POST is exfiltration**.
- Request bodies can be compressed/encrypted at the application layer.
- Chunked/streamed HTTP, HTTP/2 multiplexing, and long-lived connections complicate quotas/inspection.
- CDNs and shared SaaS domains reduce **destination reputation** precision across accounts.
- TLS interception can break client-certificate auth or certificate pinning.
- Not every proxy sees **HTTP/3/QUIC** or direct TCP bypasses.

### 9.3. Sample access log

~~~json
{
  "timestamp": "2026-11-28T10:03:11+07:00",
  "dataset": "synthetic-training-event",
  "user_ref": "employee-lab-042",
  "device_ref": "laptop-lab-17",
  "process_ref": "browser-approved",
  "destination_service": "cloud-storage-lab",
  "destination_tenant_class": "unapproved-personal",
  "http_method": "PUT",
  "request_bytes": 73400320,
  "response_status": 201,
  "policy_action": "alert",
  "tls_observation_mode": "approved-application-layer-proxy",
  "content_inspected": false,
  "request_id": "req-lab-https-egress-017",
  "synthetic": true
}
~~~

This record shows **high `request_bytes`**, an **unapproved `destination_tenant_class`**, and a success status. That combination warrants investigation. Yet because `content_inspected=false`, the log does not prove the payload held PII or secrets. If the logging point lacks tenant differentiation, never fabricate `destination_tenant_class` from hostname alone.

### 9.4. Reverse proxy vs forward proxy

A reverse proxy protects **services published by the organization to clients**; a forward proxy/SWG controls **clients exiting to the Internet**. A public WAF/ingress gateway protecting inbound APIs **does not automatically see employee uploads to external SaaS** if those flows take another route.

## 10. Endpoint telemetry, EDR, and file-level DLP

**Endpoint DLP** and **EDR** have an advantage when correlating **file access, processes, user sessions, and network connections** on the source host without needing to decrypt all HTTPS at a gateway.

### 10.1. High-value signal sequence

Example inspection chain:

1. A user/process accesses a folder containing data classified as sensitive.
2. An application creates an archive or aggregates multiple documents per workflow.
3. The process initiates an HTTPS upload to an unlisted service.
4. SaaS audit/endpoint DLP indicates the target is a **personal account**.
5. No change ticket or business approval exists for the data transfer.

Multiple consistent signals form stronger evidence than **a single file read or a single large flow**.

### 10.2. Process identity

EDR can provide:

- Process executable path, signer, parent process, and process tree.
- User context, device ID, and agent health.
- File read/write/access events per policy/capability.
- Per-process network connection metadata.
- Alerts on anomalous behavior or malware.

**A valid process name or signer does not prove an upload is authorized.** Approved browsers or sync tools can still be misused; conversely, valid backup scripts can look like data-packaging jobs.

### 10.3. File classification

DLP can leverage:

- Organization-applied data labels.
- Policy-based sensitive pattern detection.
- Exact Data Match (EDM) or fingerprinting where authorized.
- File metadata, repository ownership, share permissions, and policy labels.
- User/app context to distinguish legitimate business tasks.

Classifiers have **false positives/false negatives**. Application-encrypted data, format transformations, or nested archives can evade a sensor's inspection; never conclude "no DLP match = no sensitive data."

### 10.4. Endpoint coverage

Ask:

1. How many **managed devices** are running healthy DLP/EDR?
2. Do policies apply across **macOS, Windows, Linux, mobile/BYOD** appropriately?
3. Are interactive user uploads separated from **background services, backups, or agents**?
4. Do agents see traffic from **containers, virtual machines, and browser isolation**?
5. Are offline mode, tamper resistance, log buffering, and health alerts in place?

Missing agents or telemetry coverage is a **measurement risk**, not proof of zero data transfers.

## 11. SaaS, CASB, and distinguishing enterprise vs personal accounts

**Cloud Access Security Brokers (CASB)** and SaaS Security Posture Management (SSPM)/SaaS audits assist visibility into cloud service usage. Distinguish two common approaches:

- **Inline control:** traffic traverses a proxy or access point capable of evaluating identity, app, session, and policy.
- **API-based/out-of-band integration:** the product uses SaaS APIs to read audits, sharing activity, files/permissions, or policy events within granted scope, without seeing every network packet.

### 11.1. Limitations of each approach

| Approach | Advantages | Limitations |
|---|---|---|
| Inline SWG/CASB | Real-time request decisions; can block uploads before completion | Requires traffic to pass PEP; TLS visibility/compatibility |
| SaaS API audit | Knows user, account/tenant, sharing links, object IDs, API actions | Latency, API rate limits, retention, access permissions |
| Endpoint DLP | Binds files/classifications to process/user before upload | Misses unmanaged endpoints or SaaS-to-SaaS |
| Cloud activity audit | Knows cloud roles, buckets/objects/tenants, resource events | Often lacks payload contents or full external endpoints |

### 11.2. Domain allowlists are insufficient

An organization uses enterprise storage at `storage.provider.example.test`. A user can simultaneously sign into a **personal account** on the same domain/platform. If policy says only "allow provider domain," it may fail to tell uploads to the **enterprise tenant** apart from uploads to a **personal tenant**.

Solutions may include:

1. Defining **approved tenant/account IDs**.
2. Using native SaaS sharing restrictions and audit APIs where supported.
3. Enforcing **tenant restrictions** at the identity/proxy layer if supported by the product.
4. Using endpoint DLP to bind data classification to sharing actions.
5. Evaluating browser profiles, managed apps, and device posture.
6. Testing **web UIs, API clients, mobile/desktop sync, and service accounts**.

Do not assume every SWG can extract account IDs from encrypted traffic, or that all SaaS platforms support tenant restrictions identically.

### 11.3. Link sharing is not the same as uploading

In some SaaS platforms, data already resides in an approved tenant yet a user alters **sharing permissions** to create a public link or invite external guests. No large HTTPS upload happens at that moment. Hence **exfiltration detection must not rely solely on outbound bytes**; combine **share-link, invite, download, and external-access audits**.

### 11.4. SaaS-to-SaaS transfers

A SaaS app integrated with another SaaS can transfer data **directly in the cloud**, bypassing corporate offices, VPNs, and Internet gateways. Inventory **OAuth grants, third-party integrations, connector permissions, app-to-app exports, webhook destinations**, and SaaS API logs.

### 11.5. Which tenant has permission for the data?

A file copied to an **enterprise cloud tenant** can still leak if the folder is shared publicly. Conversely, a transfer to an external vendor under an approved contract and DPA can be legitimate. Assessments must rest on **resource owner, contract/authorization, and data transfer policy**, not simply "internal vs external."

## 12. Cloud workloads, containers, and Kubernetes egress

Cloud workloads can transmit HTTPS data via **NAT Gateways, egress firewalls, service mesh egress gateways, HTTP proxies, private endpoints, or direct Internet gateways**. Not all flows pass through the employee SWG.

### 12.1. Workload identity and data sources

For servers/cloud, correlate:

- **Service accounts/workload identities, cloud roles, Pods/namespaces**, nodes, and images.
- Data access events from databases, object storage, or secrets managers.
- Destination FQDNs/IPs, TLS identities, and egress paths.
- IaC/deployment changes, CI/CD job identities, scheduled jobs.
- NetworkPolicy/security group/firewall and proxy policy decisions.

**One public NAT IP often represents many Pods or VMs**; logs must be rich enough to attribute to the exact workload rather than the shared NAT host.

### 12.2. Kubernetes NetworkPolicy

Standard **Kubernetes NetworkPolicy** primarily describes **L3/L4 connectivity** via Pods/namespaces/IPBlocks/ports. It **is not a DLP classifier and has no portable FQDN allowlist field across all CNIs**.

A NetworkPolicy forcing workloads through an egress gateway/proxy can help, yet you must verify:

1. The CNI actually **enforces egress**.
2. Pod/namespace selectors are accurate.
3. DNS paths/CoreDNS/NodeLocal DNSCache still work.
4. HostNetwork, privileged pods, NodePorts, sidecar bypasses, and IPv6 are checked separately.
5. NAT/Service translation does not open unintended paths.

### 12.3. Egress gateways and per-workload policies

~~~mermaid
flowchart LR
    W["Approved workload Pod"] -->|"Egress only to approved proxy"| G["Kubernetes/Cloud egress gateway"]
    G -->|"HTTPS to approved SaaS/API"| EXT["Approved destination/account"]
    W -. "No direct Internet route" .-> UN["Other endpoints"]
    G -. "Flow + proxy telemetry" .-> S["Security analytics"]
    DB[("DB/Data store")] -. "Access audit" .-> S
    W -. "Workload identity" .-> S
~~~

**An egress gateway does not automatically stop another Pod from calling internal backend databases**; east–west microsegmentation and application authorization are required. Nor does it prove data is not leaking via **private endpoints or other cloud accounts**.

### 12.4. Cloud private endpoints

Private endpoints route traffic privately without touching the public Internet. Yet transfers across **cloud accounts/tenants** still require egress and data-access scrutiny:

- Which IAM role is allowed to write to the bucket/object?
- Do resource policies permit cross-account writes?
- Are KMS keys/certificates and object audits complete?
- Which data is copied, and which account is the destination?

**A private path does not mean authorized data sharing.**

### 12.5. Serverless and managed services

A cloud function, ETL service, or managed export job may not run under traditional CNIs/agents. Use appropriate **cloud audits, IAM/resource policies, API gateway/proxy integrations, and provider telemetry**; do not expect laptop EDR to detect these events.

## 13. Behavioral and role-based HTTPS traffic baselines

A **baseline** describes normal behavior of a user, service, application, or device over time and context. Never apply a single hard threshold like **"uploads over 100 MB are exfiltration"** across all cases.

### 13.1. Baseline dimensions

| Dimension | Example | Reason |
|---|---|---|
| **User/role** | Finance, developer, HR, contractor | Different data usage profiles |
| **Workload/process** | Browser, backup agent, CI job, database export | Automated vs interactive flows differ |
| **Destination class** | Approved enterprise SaaS, vendor API, unknown | Transfer permissions vary |
| **Data class** | Public, internal, confidential, restricted | Risk severity varies |
| **Time** | Business hours, monthly backup, quarter-end close | Legitimate seasonality exists |
| **Direction** | Uploaded vs downloaded bytes | Only outbound reflects exfil questions |
| **Device trust** | Managed/compliant, unmanaged | Posture context |
| **Account/tenant** | Enterprise-approved vs personal/unmanaged | Same domain can host multiple targets |
| **Region/network** | Office, VPN, roaming, cloud region | Latency and routing differ |

### 13.2. Simulated baseline example

| Activity | Median upload/day (simulated) | P95 upload/day (simulated) | Notes |
|---|---:|---:|---|
| Sales → approved CRM | 30 MB | 120 MB | Many approved customer docs |
| Engineering → approved artifact registry | 450 MB | 3 GB | Large build artifacts are normal |
| Backup job → approved object storage | 90 GB | 140 GB | Follows dedicated backup schedule |
| HR → approved HR SaaS | 15 MB | 65 MB | Sensitive data despite small size |
| Contractor → restricted support portal | 4 MB | 18 MB | Narrow permissions, short term |

**These figures are training illustrations, not industry benchmarks.** In operations, collect baselines over sufficient periods, categorize workflows, and track seasonal jobs rather than applying uniform thresholds.

### 13.3. Rolling baselines

A detector can compare **hourly/daily upload bytes** against rolling medians, percentiles, or robust statistics within meaningful cohorts. When cohort sample sizes are small, use **peer-group baselines and expert review** instead of arbitrary thresholds derived from a few sessions.

### 13.4. Do not learn from already-compromised data

If the training window already contains out-of-policy sharing, detectors may treat it as "normal." Therefore:

- Identify **approved workflows** with business owners.
- Exclude/tag known incident periods.
- Track policy drift when new apps or reporting cycles change.
- Never auto-update baselines immediately upon anomalous activity.

### 13.5. A small upload can be critical

A file containing an API key or a small customer list can fall below any volume threshold. **Data sensitivity and destination authorization** outweigh raw size. Pair **content-level policies at authorized observation points** with **source access events**.

## 14. Behavioral analytics and anomaly detection

### 14.1. High-value signals

1. **New destination** never previously seen for the user/workload and unapproved.
2. **Anomalous upload spike** relative to same-role/process baseline.
3. **Unusual time/window** inconsistent with work/backup schedules.
4. **Sensitive data access/export** immediately preceding an outbound flow.
5. **Process deviation**: an unapproved app connecting outward.
6. **New SaaS tenant/account**, especially personal/unmanaged.
7. **IdP/EDR risk**: risky sessions, non-compliant devices, or alerted processes.
8. **Multiple unrelated destinations** within a short window.
9. **Policy bypass indicators**: direct egress/proxy bypass, different IPv6 paths.
10. **Contractor/privileged context** accessing data outside role scope.

### 14.2. Time-based correlation

Simulated sequence:

~~~text
09:01  IdP: user signs in from a verified device.
09:02  Data audit: user reads multiple "Restricted" documents.
09:04  Endpoint: a process outside normal workflows reads those files.
09:05  Proxy: 65 MB upload to an unapproved SaaS tenant.
09:05  Firewall: corresponding outbound network flow.
09:06  SaaS audit: target account receives new object, if audit access exists.
~~~

This sequence builds an **investigable exfiltration hypothesis**, yet the SOC must still check **data transfer tickets, owner approvals, target accounts, and identity mapping accuracy**. Never automatically conclude confidential data leaked simply because upload bytes approximate the read file size.

### 14.3. Principles for reducing false positives

- Exclude **approved backup/ETL schedules** with owners, right service identities, and destination accounts.
- Never create permanent allow exceptions solely by process name.
- Use **destination tenant/account** instead of generic domains when data exists.
- Separate release pipeline/artifact uploads from customer data.
- Use peer baselines and account for periodic events like quarterly reporting.
- Require **at least two independent evidence sources** before harsh automated containment in sensitive workflows, unless policy mandates blocking an explicit violation.

### 14.4. Do not confuse volume with intent

A user uploading many small files instead of one large file can still be a valid workflow. Similarly, midnight uploads may stem from timezones or batch processing. **Volume, timing, and domain** are only signals; **permissions and destination data** establish out-of-policy actions.

### 14.5. Baseline drift and versioning

Every detection policy should record **version, effective date, baseline window, data sources, permitted fields, and owner**. When systems migrate to a new provider, re-evaluate rules rather than firing mass alerts and disabling everything.

## 15. Data classification and DLP policies

### 15.1. Data classification

A model may use:

| Label | Example | Suggested data-transfer rules |
|---|---|---|
| **Public** | Published documents | May be shared externally if lawful |
| **Internal** | Internal guides | Approved channels/enterprise targets only |
| **Confidential** | Contracts, business metrics | Approved destination/recipient + audit |
| **Restricted** | Customer records, secrets, sensitive data | Strict allowlist, IAM, encryption, DLP |

**Classification levels are illustrative.** Organizations must follow internal/legal rules, asset owners, and specific datasets.

### 15.2. Context-aware policies

| Data class | Destination | Principal | Suggested action |
|---|---|---|---|
| Public | Public company CDN | Approved publisher | Allow + publish audit |
| Internal | Enterprise storage tenant | Managed employee | Allow per app policy |
| Confidential | Approved partner API | Approved service account | Allow with encryption, least privilege, logs |
| Confidential | Unmanaged personal cloud account | Employee | Block/quarantine or require approval per policy |
| Restricted | Unknown/unmanaged endpoint | Any | Deny + incident triage |
| Restricted | Approved legal/HR vendor | Authorized workflow | Conditional allow, audit, and retention |

### 15.3. Types of DLP evidence

- Labels on files/document repositories.
- Exact data matches/fingerprints of protected documents.
- User/service cloud data access/export actions.
- Endpoint file access and process-to-network correlation.
- Inline content inspection when authorized and capable.
- SaaS tenant/account permission changes and download/export events.

### 15.4. Do not infer from MIME/Content-Type

Client/server-declared HTTP `Content-Type` may not match real contents. File extensions, MIME types, and compression also fail to determine data sensitivity. **DLP policies require content/label/source ownership combined with authorization**, not easily altered metadata.

### 15.5. Watch small data and secrets

Data exfiltration can consist of **one token, one SSH key, or a DB query exporting a few rows**. Add detection for **secrets access, unusual copy/export, external sharing, and cross-account permission changes** even when total egress bytes are low.

## 16. TLS inspection: value, risks, and limits

**TLS inspection** at an authorized proxy typically involves terminating client TLS and forwarding requests over another secure session to upstream. This is a **serious trust and privacy decision**, not merely flipping a firewall switch.

### 16.1. What can TLS inspection help with?

Depending on proxy and app, inspection can:

- Reveal **HTTP method/path/request metadata** to detect uploads.
- Check **file labels, data patterns, document fingerprints** with DLP engines.
- Enforce **destination categories, tenant/account restrictions** when identification is supported.
- Block or quarantine requests before payloads reach destinations.
- Log policy decisions and necessary evidence.

### 16.2. Costs and risks

| Issue | Risk | Control |
|---|---|---|
| **Private data visibility** | Proxy/operators can view sensitive content | Legal/HR approval, least privilege, redaction |
| **Private CA deployment** | Misissued CA/trust creates MITM risk | Protect keys/HSMs, manage cert lifecycles |
| **Certificate pinning** | Clients reject MITM proxy despite valid endpoints | Approved bypass evaluation or endpoint DLP |
| **Client mTLS** | Proxy alters peer identity and client cert handshake | Use pass-through or proper identity-binding design |
| **TLS 1.3/ECH/QUIC** | Traffic may not be observable as expected | Verify protocols/visibility rather than assuming |
| **Latency/performance** | TLS/session overhead, proxy capacity bottlenecks | HA, scaling, SLOs, canaries |
| **Sensitive apps** | Banking/health/employee private sessions over-collected | Justified exclusion policies and data minimization |
| **Certificate validation** | Proxy skipping upstream validation enables MITM | Mandate upstream trust/hostname verification |
| **Data residency** | Payloads/logs traverse out-of-scope PoPs | Data plane placement and retention agreements |

### 16.3. Limits when HTTPS carries inner encrypted payloads

If an app **encrypts files at the application layer before upload**, even a TLS-terminating proxy sees only ciphertext/opaque objects. Hence **endpoint DLP, source repository labels, and SaaS/object audits** remain necessary. Never guess contents from ciphertext size.

### 16.4. Exclusion policies must have owners

Some apps require **TLS inspection bypass** for privacy or compatibility. Each exception should record:

1. Host/app/owner and rationale.
2. Exempt user/device/resource scope.
3. Compensating protections: endpoint DLP, SaaS audits, IAM/tenant restrictions.
4. Review deadline.
5. Confirmation that **bypassing inspection does not mean bypassing the rest of egress policy**.

**Never forge certificates or disable upstream TLS identity checks to hide interception failures.** If a proxy cannot support an app, choose a designed routing mode rather than silently downgrading security.

### 16.5. Measurable coverage goals

Instead of claiming "100% of HTTPS is inspected," report:

- Percentage of traffic passing through approved proxies.
- Percentage of traffic eligible under TLS inspection policy.
- Exclusions with owners, reasons, and deadlines.
- Count of opaque/TLS passthrough sessions.
- Endpoint DLP and SaaS audit coverage for uninspected traffic.
- Direct egress/IPv6/QUIC path detection.

## 17. HTTP/2, HTTP/3/QUIC, ECH, and observability shifts

### 17.1. HTTP/2 over TLS

HTTP/2 multiplexes many streams over a single TLS connection. Passive observers see **connection-level flows** without separating individual HTTP requests/responses unless decrypting. TLS-terminating proxies can emit **per-request/per-stream metrics**, though products differ in buffering, size limits, and log schemas.

### 17.2. HTTP/3 over QUIC

HTTP/3 uses QUIC over UDP (commonly UDP 443). SWGs/NGFWs handle QUIC differently from HTTPS/TCP; some observe only network metadata, while others provide QUIC-aware logging or steer traffic onto managed paths per policy.

**Do not treat all UDP 443 as exfiltration or assume "blocking QUIC blocks HTTPS data exfiltration."** Browsers may fall back to TCP, valid apps may suffer added latency, and HTTPS uploads remain possible via other channels.

### 17.3. TLS 1.3 and ECH

TLS 1.3 reduces handshake metadata visible to passive sensors; ECH, when supported, shields sensitive ClientHello details further. On those flows:

- Do not build rules requiring **true SNI** to appear on the wire.
- Do not assume passive observers can read server certificates.
- Rely on **endpoint process/app visibility, approved DNS/proxies, flow stats, and SaaS API audits** to close gaps.

### 17.4. Encrypted DNS and resolver governance

Apps using DoH/DoT may not appear in managed DNS logs. Good policy specifies **approved DNS resolvers**, paired with **privacy and compatibility reviews**. Do not expose raw query names purely for monitoring if endpoint DLP/tenant audits already cover the use case.

### 17.5. WebSockets and long-lived HTTP connections

Apps may use WebSockets or long-running streams; uploads are not packaged into discrete HTTP POSTs. For such flows, track **duration, directional bytes, identity, destination, and application-level messages** where endpoints/apps log appropriately.

### 17.6. QUIC connection migration

QUIC can migrate paths across network changes. If firewalls/collectors use simple 5-tuples, session aggregation and attribution may behave counterintuitively. Rely on **sensor semantics, endpoint identity, and request/connection IDs when provided**, normalizing before comparing against thresholds.

## 18. Egress bypass: paths to inspect and defend

An egress policy is effective only when **all workload-relevant paths are covered**. In detection, a "bypass" may be a misconfiguration, a legacy workload skipping the proxy, or deliberate PEP evasion. Never classify root cause without evidence.

### 18.1. Commonly overlooked observation paths

| Path | Why it can be missed | Control |
|---|---|---|
| **Direct TCP 443** | Workload skips proxy or app ignores PAC | Network egress allowlists, endpoint/process telemetry |
| **HTTP/3/QUIC UDP 443** | Proxy supports only HTTPS/TCP or logs differently | Protocol-aware monitoring and appropriate policy |
| **Public IPv6 egress** | Firewall policies cover only IPv4 | Dual-stack egress inventories and tests |
| **Alternate Cloud NAT** | Subnet routes to unmanaged NAT/gateway | Route/firewall audits, centralized egress |
| **Private cloud endpoints** | Does not pass Internet SWG | IAM/object audits, private endpoint policies |
| **SaaS-to-SaaS transfers** | Does not originate from corporate devices | SaaS OAuth/integration inventories and API audits |
| **Unmanaged/BYOD devices** | Lacks endpoint DLP/EDR | Browser restrictions, SaaS controls, ZTNA posture |
| **Kubernetes hostNetwork/privileged** | Can bypass default CNI egress policies | Admission controls, host firewalls, privilege limits |
| **Alternate proxies/VPNs** | Routes through unlogged infrastructure | Asset inventories and Zero Trust route checks |
| **Encrypted DNS to other resolvers** | Corporate DNS logs miss queries | Approved resolver policies, alternative telemetry |
| **Out-of-band partner links** | Traffic bypasses Internet gateway | Partner gateways, contracts, routes, and audits |

### 18.2. Do not use a generic domain allowlist as complete DLP

If `cloud-storage.example.test` is approved while the target is a personal account, domain allows match yet **data transfer authorization** fails. Add **account/tenant-aware policies, classification, and backend audits**.

### 18.3. Direct IPs and certificate identity

A process can open an HTTPS connection to an IP while the certificate still uses a hostname; conversely, TLS handshakes may fail on hostname mismatch. For security detection, **do not assume a client lacked a domain simply because flow logs show no DNS query**; cross-check endpoint/proxy TLS server names and routes when authorized.

### 18.4. IPv6 is not an optional exception

In dual-stack environments, an IPv4 policy blocking unapproved targets can be rendered ineffective if IPv6 routes remain open. **Test UDP/TCP, A/AAAA, client fallbacks, IPv6 firewalls, and cloud load balancers** matching your topology.

### 18.5. Defensive principles

1. Inventory **all egress points and routing domains**.
2. Default-deny to particularly sensitive network segments where appropriate, with approved exceptions.
3. Centralize Internet egress via **approved SWGs/proxies/firewalls** for controlled workloads.
4. Protect cloud/Kubernetes **routes/NAT/security groups**, not only Pod configs.
5. Block or detect **proxy bypasses/tenant misuse** per product capability.
6. Maintain telemetry coverage for **private transfers and SaaS APIs**.
7. Test **positive workflows** and **negative paths** from authorized environments.

**Do not use specific bypass techniques on unauthorized production systems.** In labs, simulate policy decisions or use synthetic endpoints in isolated test networks.

## 19. Designing multi-signal detection rules

A strong rule expresses **conditions, evidence, thresholds, exceptions, confidence, and actions**. No single threshold fits every enterprise.

### 19.1. Signal groups

| Code | Signal | Strengths | Limitations |
|---|---|---|---|
| **S1** | Upload bytes exceed role/process baseline | Easy to measure from flows | Blind to content |
| **S2** | Unapproved SaaS tenant/account | Pinpoints destination type | Requires CASB/API/proxy support |
| **S3** | Sensitive data read/export before upload | Links data source | Audits may lag or lack user binding |
| **S4** | New destination/risky domain | Flags unusual endpoints | Reputation false positives |
| **S5** | Unusual process/device posture | Adds endpoint suspicion | Process may be legitimate |
| **S6** | Out-of-hours or off-schedule pattern | Finds workflow deviations | Timezones/batches/shifts |
| **S7** | Direct/proxy-bypass egress | Catches coverage violations | Legitimate system exceptions exist |
| **S8** | External sharing permission change | Needs no upload bytes | Available only with SaaS API audits |
| **S9** | Privileged access or suspicious IdP event | Adds risk context | Does not directly prove data loss |
| **S10** | DLP content/classification match | Stronger data evidence | False negatives and visibility limits |

### 19.2. A correlation strategy

Illustrative examples:

- **Low priority:** S1 alone, when an app's baseline is still unstable.
- **Medium priority:** S1 + S4, process lacks an owner or approval.
- **High priority:** S1 + S2 + S3, same user/device within a reasonable time window.
- **Critical review:** S3/S10 tying Restricted data to an unapproved destination/account with confirmed transfer evidence or active compromise indicators.

**Priorities depend on enterprise policy**, not a universal formula automatically declaring an incident.

### 19.3. Fields that must be normalized

An event correlation record may need:

~~~text
timestamp_utc
identity.user_id / identity.service_id
endpoint.device_id / workload.pod_uid
process.entity_id
data.resource_id / classification / owner
network.flow_id / src_original / src_nat / dst / transport
proxy.request_id / method / bytes_up
destination.domain / cloud_tenant_id / account_id
policy.id / version / action
evidence.source / confidence / visibility_limit
~~~

If a source lacks `cloud_tenant_id` or `bytes_up`, mark it `unknown`/`not_observed`; never fabricate exact values from destination IPs or total bytes.

### 19.4. Time windows and causality

A database export and an upload close in time do not necessarily carry the same data. The SOC needs:

- Matching subject/device/process chains, not just the same NAT IP.
- Normalized timestamps and clock synchronization.
- Source/destination data linked by IDs/labels or compatible evidence.
- Request/session IDs when supported by proxy/app/SaaS.
- Accounting for concurrent legitimate background jobs.

### 19.5. Alert severity is not a legal verdict

Detectors aim to **prioritize investigations or enforce evidence-backed policy**, not assert motive or accuse individuals from a few signals. Triage requires human review and false-positive correction mechanisms.

## 20. Risk scoring and defensive decision models

Scoring helps SOC prioritization, yet works only if **score increases are explainable** and false-positive rates are measured. Below is a training illustration, **not a production-ready model or industry standard**.

### 20.1. Illustrative weighting table

| Signal | Example points | Evidence required |
|---|---:|---|
| Upload exceeds peer-group p95 multiple times | +10 | Directional flow/proxy bytes and sufficient baseline sample |
| Unapproved destination SaaS account | +25 | CASB/SaaS/tenant-aware policy |
| Confidential/Restricted data class recently accessed | +25 | Data access/DLP/file label for same principal |
| Device has high-risk EDR alert | +20 | Verified EDR finding |
| New destination lacking business owner | +10 | App inventory and domain/account metadata |
| Direct egress bypassing approved proxy | +15 | Real route/firewall evidence |
| Matches approved backup/release schedule | −25 | Job owner, service identity, schedule, approved destination |
| Valid data-transfer ticket exists | −20 | Matching ticket resource/scope/time/owner |

**Never add points when a source lacks data.** Without a tenant ID, do not add +25 just for the provider's domain. When multiple sensors log copies of the same event, prevent **double counting**.

### 20.2. Safe event-processing pseudocode

~~~text
function detectPossibleHttpsExfil(events, baselines, appCatalog):
    observations = normalizeAndDeduplicate(events)
    groups = correlateByTrustedIdentityAndTime(observations)
    findings = []

    for group in groups:
        evidence = []
        limitations = []

        if group.hasVerifiedUploadBytes and baselineIsReliable(group):
            if uploadDeviatesMaterially(group, baselines):
                evidence.append("unusual_outbound_volume")

        if group.saasAccountId is verified:
            if not appCatalog.isApprovedAccount(group.saasAccountId, group.subject):
                evidence.append("unapproved_destination_account")
        else:
            limitations.append("destination_account_not_observed")

        if group.hasVerifiedSensitiveDataAccess:
            evidence.append("sensitive_data_access_near_transfer")

        if group.hasVerifiedEndpointRiskAlert:
            evidence.append("endpoint_risk")

        if group.networkPathIsOutsideApprovedEgress:
            evidence.append("egress_policy_gap")

        if matchingApprovedBusinessWorkflow(group, appCatalog):
            evidence.append("approved_business_context")

        confidence = scoreWithEvidenceQuality(
            evidence, limitations, preventDoubleCounting=true
        )
        if confidence warrants review:
            findings.append({
                "subject": group.redactedSubject,
                "resource": group.resourceId,
                "evidence": evidence,
                "limitations": limitations,
                "priority": confidence,
                "recommendation": "human_review_or_policy_action"
            })

    return findings
~~~

### 20.3. Separating risk scores from actions

A high score **does not authorize automatically locking accounts, deleting files, or exposing identities**. Actions must reflect severity, evidence certainty, policy rules, sensor reliability, and business disruption risk.

Policies may choose:

- **Observe:** log and build baselines.
- **Alert:** create a case with evidence and business context.
- **Warn/justify:** prompt the user for business confirmation where supported.
- **Block transfer:** stop an upload clearly violating DLP policy at the PEP.
- **Quarantine session/device:** only within incident workflows with rollback/owners.
- **Revoke credentials/permissions:** when account compromise evidence exists and is approved.

### 20.4. Confidence tiers

| Tier | Example evidence | Interpretation |
|---|---|---|
| **Low** | One large flow to a cloud IP | Quantitative anomaly; lacks data/destination context |
| **Medium** | Large flow + new process + uncataloged destination | Needs triage and ownership verification |
| **High** | Restricted file + upload to personal account + same user/device | Strong suspicion; consider policy block or containment |
| **Confirmed unauthorized transfer** | SaaS/object audit + data owner + unauthorized policy + E2E correlation | Sufficient to handle data loss per evidence; scope must be investigated |

**"Confirmed transfer" does not automatically mean "confirmed intentional user misconduct."** Intent requires separate investigation and should not be guessed inside detectors.

## 21. Illustrative analytical queries and baseline thresholds

A useful query must state **schema, byte units, time windows, data sources, and missing-data handling**. The example below uses **hypothetical SQL over a normalized table**, not a query for any specific SIEM/cloud vendor.

### 21.1. Logical schema

~~~text
egress_flow_events(
    timestamp_utc,
    identity_id,
    device_or_workload_id,
    destination_account_class,
    destination_service,
    transport_protocol,
    bytes_client_to_server,
    bytes_observed,
    path_approved,
    telemetry_source,
    event_id
)
~~~

`bytes_client_to_server` is populated only when the flow collector confirms direction; otherwise leave `NULL` and exclude from directional upload calculations. `destination_account_class` may be `approved`/`unapproved`/`unknown`, only when the source has a way to verify real tenants/accounts.

### 21.2. Outbound aggregation query

~~~sql
-- PSEUDO SQL FOR LAB DATA; DO NOT RUN ON PRODUCTION DATABASES.
-- Input table is already deduplicated and direction-normalized.
SELECT
    identity_id,
    device_or_workload_id,
    destination_service,
    destination_account_class,
    COUNT(*) AS observed_flows,
    SUM(bytes_client_to_server) AS bytes_up_observed
FROM egress_flow_events
WHERE timestamp_utc >= :window_start_utc
  AND timestamp_utc < :window_end_utc
  AND bytes_client_to_server IS NOT NULL
  AND transport_protocol IN ('TCP', 'UDP')
GROUP BY
    identity_id,
    device_or_workload_id,
    destination_service,
    destination_account_class;
~~~

This query **only aggregates observed data**; it does not determine data sensitivity or lawful behavior. `SUM` over sampled/duplicated flows can distort results and must be normalized first.

### 21.3. Adding baseline/risk context

Instead of hardcoding 100 MB, use:

~~~text
daily_upload_observed = sum(verified_client_to_server_bytes)
peer_baseline_p95 = approved_benchmark(role, app, destination, weekday)
ratio = daily_upload_observed / max(peer_baseline_p95, safe_denominator)

if ratio is unusual and
   (unapproved_account or sensitive_source_data or high_risk_process):
    create_temporary_investigation_finding()
else:
    retain_observation_for_trend_analysis()
~~~

Variables represent **conceptual logic**. Never apply `ratio > N` uniformly across cohorts when a 50 KB HR record can be far more sensitive than a 100 GB backup.

### 21.4. Handling missing fields

| Missing field | How to interpret |
|---|---|
| **User identity** | May know only device/workload; never infer user from NAT IP |
| **Process name** | Never assume all traffic came from a browser |
| **Tenant/account ID** | Cannot tell enterprise vs personal from SaaS IP alone |
| **HTTP method** | Cannot infer POST from TCP 443 |
| **Upload byte direction** | Cannot infer from total flow bytes |
| **Data classification** | Never auto-label Restricted from file size |
| **Policy verdict** | Never guess allow/deny; read enforcement logs |
| **Exact transfer completion** | Open connection does not prove file transfer finished |

### 21.5. Do not turn queries into excessive surveillance records

Identity fields require **purpose limitation, access controls, and retention**. Never build permanent tables joining every user URL with HR profiles merely to satisfy a few DLP use cases; store properly scoped evidence and avoid unnecessary data collection.

## 22. Product-neutral egress and DLP policy

The YAML below expresses **security intent** and cannot be pasted directly into firewalls, Kubernetes NetworkPolicy, SWGs, CASB, DLP, or SIEMs. Every entry must map to **control implementations + owners + test evidence**.

~~~yaml
httpsEgressDlpPolicy:
  name: detect-and-control-unauthorized-https-data-transfer
  environment: isolated-training
  owners:
    network: network-security
    endpoint: endpoint-security
    data: data-governance
    identity: identity-platform
    operations: soc
  protectedData:
    classificationLabels:
      - Public
      - Internal
      - Confidential
      - Restricted
    assignOwnerPerDataset: true
    trackApprovedExportWorkflows: true
  subjectAndDevice:
    identitySource: verified-idp-or-workload-identity
    postureSource: managed-edr-mdm
    noIdentityAttributionFromNatAlone: true
    protectSensitiveWorkloadCredentials: true
  destinationPolicy:
    approvedServices: owned-business-catalog
    approvedSaasTenants: explicitly-reviewed-account-ids
    distinguishPersonalAccountsWhenObservable: true
    prohibitUnapprovedSharingOfRestrictedData: true
    restrictCrossCloudAccountWrites: true
  networkPath:
    routeProtectedWorkloadsViaApprovedEgress: true
    manageDirectIpv4Ipv6Paths: true
    inventoryHttp3Quic: true
    documentApprovedDnsResolvers: true
    protectKubernetesHostNetworkPaths: separately
    protectPrivateEndpointsAndSaasToSaasFlows: separately
  inspection:
    requireLegalPrivacyReview: true
    doNotAssumeEveryTlsSessionIsDecryptable: true
    requireUpstreamTlsIdentityValidation: true
    exemptSensitiveCategoriesByReviewedPolicy: true
    coverExemptTrafficWithAlternativeSignals: true
  detection:
    learnBaselinesByRoleAndApplication: true
    normalizeUploadDirection: true
    useVerifiedAccountTenantIdentifiers: when-supported
    correlateDataAccessWithTransfers: true
    weightSensitiveDataMoreThanVolumeAlone: true
    avoidDuplicateSignalInflation: true
    requireEvidenceQualityAndLimitations: true
  actions:
    lowConfidence: observe
    mediumConfidence: triage-alert
    confirmedRestrictedDataToUnapprovedDestination: block-and-investigate
    highImpactContainment: human-approved-incident-process
    preserveAuthorizedBusinessOperations: true
  governance:
    auditAllPolicyAndExceptionChanges: true
    requirePositiveAndNegativeTests: true
    assignExceptionOwnersAndExpiry: true
    redactSensitiveTelemetry: true
    retainDataAccordingToApprovedPolicy: true
    verifyActualControlCoverage: true
    maintainRollbackPlan: true
~~~

### 22.1. Why does this policy not block traffic on its own?

For example, `prohibitUnapprovedSharingOfRestrictedData: true` is only a declaration. Real configuration requires:

- Data classification/label sources.
- Verifiable destinations and accounts/tenants.
- A PEP capable of blocking session uploads.
- Closing bypass flows at firewalls/endpoints/cloud.
- Exception owners and alerting.
- Testing that **lab files labeled Restricted are blocked**, while valid reports transfer cleanly.

### 22.2. Do not substitute DLP for IAM

DLP can detect or block a sharing action; IAM/authorization governs **who can read/export data in the first place**. An attacker holding an overly broad valid token can read the whole system prior to upload. Defense needs **least privilege at the data source** alongside egress policies.

### 22.3. Policies for applications with end-to-end encrypted payloads

If a proxy cannot read payloads due to app-layer encryption, policies must rely on **endpoint data labels, account authorization, transfer metadata, SaaS audits, and source access controls**. Never fabricate DLP content-match results.

### 22.4. Enforcement evidence

After enabling policy, verify:

1. Valid transfers to **approved tenants** still pass.
2. Synthetic Restricted files to **unapproved accounts** are blocked at the designed layer.
3. Direct routes/proxy bypasses cannot evade required controls.
4. Alerts/incident cases include **rule ID, policy version, data sources, and source confidence**.
5. TLS inspection exclusions have owners/expiries and compensating controls.
6. Cloud/Kubernetes workloads have coverage independent of employee SWGs.

## 23. Egress prevention and response by data sensitivity

**Prevention** can occur before traffic reaches the Internet, at a proxy, endpoint, cloud IAM, or application-layer policy. Organizations should layer defenses without triggering disruptive blocks from volume anomalies alone.

### 23.1. Illustrative policy matrix

| Use case | Data sensitivity | Destination | Primary controls | Suggested action |
|---|---|---|---|---|
| Approved database backup | Restricted | Enterprise backup account | IAM, storage policy, encrypted transfer, audit | Allow per schedule and owner |
| HR export under valid ticket | Confidential | Approved HR vendor tenant | User role, data owner approval, DLP, TLS | Conditional allow + audit |
| Source artifact publish | Internal | Approved repository | Workload identity, repository access, hashes | Allow + baseline |
| User moves Internal file to personal cloud | Internal | Unapproved personal tenant | CASB/endpoint DLP/tenant policy | Warn/block per policy |
| Restricted file to unknown endpoint | Restricted | Unknown/unapproved | Endpoint DLP, egress firewall, source audit | Block + investigate |
| Unmanaged device downloads customer records | Restricted | Any | ZTNA posture, SaaS download controls, app auth | Deny per resource policy |
| SaaS public share link created | Confidential | Unrestricted external sharing | SaaS sharing policy/API audit | Disable sharing + review by permissions |
| Server workload uploads to new cloud account | Restricted | Cross-account | IAM resource policy, cloud audit, egress controls | Deny/review per approval |

### 23.2. Block at the data source when appropriate

If Restricted data must never leave a database, **database/export permissions** can eliminate the need to classify encrypted HTTPS flows downstream. Coordinate:

- Least-privilege SELECT/EXPORT and field/row-level restrictions.
- API scopes and object/tenant authorization.
- KMS, access logs, and data classification.
- Approved data export workflows with owners/tickets.
- DLP/egress policies at system exit points.

**An HTTPS connection can be technically secure while still violating data permissions**; source-side controls often carry stronger business signals than firewalls.

### 23.3. Block at the destination/account

Restricting uploads to **personal SaaS accounts** may require tenant/account-aware brokers, not merely domain/IP allowlists. Where tenant-aware features are unavailable, use **native SaaS restrictions, managed browser/device policies, and endpoint DLP** per capability.

### 23.4. Blocks, alerts, and exceptions

Response policies should include:

- **Block** for high-confidence conditions, e.g., labeled Restricted data going to unapproved external accounts.
- **Alert/triage** for anomalous metadata with unknown payloads.
- **User guidance/justification** for unintentional mistakes where products support it.
- **Temporary exceptions** approved by data owners with time/recipient bounds.
- **Post-event reviews** to refine detection when false positives are proven.

Never add exception rules like **allow all personal storage** just because one department needs to send a few valid reports.

### 23.5. Risks of automated containment

Automatically locking accounts or isolating hosts can disrupt business availability, especially for service accounts/production clusters. For uncertain signals, prefer **evidence preservation, owner verification, and approval workflows**, unless pre-approved policies cover ultra-sensitive data.

### 23.6. Improving coverage

- Unmanaged devices: restrict downloads at the SaaS/app layer.
- Agentless workloads: cloud IAM, VPC egress, API audits.
- Uninspected TLS: endpoint data lineage + SaaS access audits.
- External third parties: contracts, app/API audits, data-handling controls.
- Hybrid/private networks: segmentation and separate egress observation points.

## 24. Runbook: investigating suspected data exfiltration over HTTPS

**Simulated scenario:** The SOC receives a proxy alert: a lab user just uploaded above-baseline data to an unlisted cloud storage account. EDR shows the device previously accessed several Confidential documents. This is a **suspicion needing investigation**, not yet grounds to conclude data volume leaked or intent.

### Phase 1 – Confirm alert and scope

1. Identify **alert ID, policy rule, data sources, confidence, and timestamp**.
2. Check whether `bytes_up` confirms direction or reflects total traffic.
3. Check whether **TLS inspection, SaaS tenant data, or endpoint labels** are present.
4. Verify destination domain/IP and **verified account/tenant identifiers**.
5. Locate the baseline for the right **role, app, process, and time window**.
6. Check for duplicate alerts from proxy, firewall, and NetFlow logging the same session.
7. Confirm the principal via **IdP/EDR/NAT correlation**, never from a shared public IP.
8. Check whether the event falls under an **approved transfer/backup/change ticket**.

**Outcome of this step:** separate genuine signals from logging errors, legitimate jobs, or missing context.

### Phase 2 – Confirm source data and flows

| Question | Evidence source |
|---|---|
| Which user/process initiated the upload? | Endpoint EDR/DLP, proxy auth session |
| Which data was read/created/exported? | File audits, database audits, object access logs |
| What label does the data carry? | Data catalog, file labels, owner |
| Is the target a domain or an exact account? | CASB/SaaS audits, proxy tenant controls |
| Did the request succeed? | Proxy completion, SaaS object creation, network/session logs |
| Is there an approved workflow? | Tickets, owners, and business schedules |
| Are there malware/account-compromise indicators? | EDR/IdP risk, process lineage |
| Did data take another channel? | Firewall/NAT/IPv6, cloud/SaaS audits |

Do not simply match `flow bytes ≈ file bytes` and claim that content was transferred. Compression, TLS overhead, multiplexing, and other apps can produce similar numbers for unrelated objects.

### Phase 3 – Assess urgency

A case is high priority when **unapproved destination account + sensitive data access + confirmed upload + credential/process anomaly** align. Still, impact must rely on:

- Data class and identified record/object counts.
- Recipient, account ownership, and external sharing potential.
- Account/workload privileges and ongoing export capability.
- Evidence of recipient data access/downloads if available.
- Incident handling rules and legal/contractual notification deadlines.

**Do not automatically conclude "100,000 records exposed" solely from 100,000 queried records** without matching export/transfer evidence.

### Phase 4 – Controlled containment

According to IR/SOC authority and confidence level:

1. **Block the exact session/destination/account/upload rule** if supported by the PEP.
2. Temporarily restrict **user/service-account access to data sources** if ongoing access risk exists.
3. Revoke suspected compromised tokens/credentials and enforce re-authentication per incident process.
4. Isolate suspected compromised endpoints per IR owner decision, weighing business impact.
5. Disable external share links or quarantine files in SaaS **via authorized features and permissions**.
6. Keep legitimate production flows running using narrow exceptions and monitoring instead of severing the entire Internet gateway.
7. Preserve logs and forensic artifacts with proper chain of custody.

Never perform **evidence deletion, remote destination tampering, or unauthorized personal-account access** to "retrieve files." If data left the organization, legal/contractual and vendor response workflows must execute under proper authority.

### Phase 5 – Root-cause investigation

- Did a user err because approved sharing channels were lacking?
- Was an account compromised via phishing/MFA fatigue/session hijacking?
- Did DLP policy miss the payload due to app-layer encryption?
- Did a domain allowlist fail to distinguish a personal SaaS tenant?
- Was egress bypassed via direct IP/QUIC/IPv6 or cloud NAT?
- Were DB/API export permissions overly broad?
- Did a connector/script/workload service account hold excess privileges?
- Did SaaS sharing rules lack external recipient restrictions?
- Were alerts delayed by API audit ingestion or flow sampling?

Separate **design**, **configuration**, **monitoring**, **account**, and **application** causes. Incidents commonly involve multiple contributing factors.

### Phase 6 – Recovery and lessons learned

1. Verify unauthorized transfers stopped using PEP/flow/SaaS evidence.
2. Restore authorized legitimate workflows rather than leaving broad disruptive blocks in place unnecessarily.
3. Tighten IAM/resource permissions and egress exceptions.
4. Add tenant-aware restrictions or endpoint DLP if gaps existed.
5. Re-test IPv4/IPv6, proxy, and SaaS-to-SaaS paths.
6. Measure MTTD/MTTR, false positives, affected objects, and revoked sessions.
7. Assign owners/actions/deadlines and perform follow-up control validation.
8. Bound case-data retention per policy and safeguard affected individuals' rights.

### 24.1. Investigation checklist table

| Item | Required status |
|---|---|
| Source user/workload | Verified / suspected / unknown |
| Device/process | Verified / suspected / unavailable |
| Sensitive data objects | Identified IDs/classification or unknown |
| Egress direction and amount | Observed metrics + sampling limitations |
| Destination domain/account | Verified account/tenant or domain-only |
| Transfer completion | Confirmed / partial / unknown |
| Unauthorized nature | Owner/policy confirmation |
| Active compromise | Evidence present / absent / unknown |
| Containment actions | Owner, time, rollback, affected systems |
| Notifications | Legal/privacy/security review as applicable |

### 24.2. Separating detection, confirmation, and impact

A detector may alert on a 200 MB upload; SaaS audits later confirm a new file; yet actual file contents remain unverified. **Record three distinct levels:** suspicious activity observed, transfer succeeded, and which data was actually affected. Never collapse them into one statement exceeding the evidence.

## 25. Case study 1: HTTPS upload to a personal storage account

**Context:** An organization uses a SaaS storage provider supporting both an enterprise tenant and personal accounts. On a managed employee laptop, the SWG logs an **180 MB** HTTPS upload to the provider's domain with zero domain-reputation alerts because the provider is reputable.

### 25.1. Simulated event sequence

~~~text
08:45  User authenticates to IdP, MFA succeeds.
09:02  Endpoint file audit: opens project reports labeled Confidential.
09:07  Endpoint DLP: those files are referenced in an upload session.
09:08  SWG: HTTPS request bytes_up spikes sharply.
09:09  CASB: target account belongs to an unapproved personal tenant.
09:10  SaaS audit: new object created in target account.
09:12  SOC: no approved transfer request found in scope.
~~~

This is a **training log**, not a real user event. Fields like DLP file links, tenant IDs, and object creation appear only when products support and are authorized to observe them.

### 25.2. Why firewalls alone miss this

The firewall sees only **destination SaaS IP/443** and total upload, allowing it because the IP/provider is trusted. It **cannot automatically identify personal tenants**, contents, or sharing permissions. This is the gap between **destination service allowed** and **destination account authorized**.

### 25.3. What increases confidence?

- Source file audits identify Confidential documents, not merely volume.
- Proxy/EDR bind the same user/device/process and time window.
- CASB confirms personal account rather than guessing from domain.
- SaaS audits confirm object creation.
- Application/data owners confirm no approval existed.

### 25.4. Appropriate actions

1. Stop subsequent uploads to the unapproved account per policy if supported by the PEP.
2. Preserve evidence and assess data impact without speculating on intent.
3. Review user coaching, phishing/account risk, and availability of sanctioned sharing channels.
4. Tighten SaaS tenant restrictions, app sharing controls, and endpoint DLP.
5. Check browser/native sync/API client paths, IPv4/IPv6.
6. Re-run positive case: approved account workflow keeps working.

### 25.5. Lesson

**Cloud provider reputation is not data authorization.** When multiple tenants share one service, you must identify the **target account/tenant or data source**, rather than merely allowing the domain name.

## 26. Case study 2: cloud workload writing data over HTTPS

**Context:** A Kubernetes analytics job has permission to read aggregated customer tables. Running under a service account, the job uploads outputs to object storage through a **cloud private endpoint**. The network team monitors only Internet egress via the employee forward proxy and sees no anomalies.

### 26.1. Investigating the context

A recent IaC change granted the workload permission to **write objects to a new cloud account**. API audits record exporting multiple objects from source storage and corresponding `PutObject` calls in the target account. The private endpoint skips the Internet gateway, and no explicit HTTPS file upload appears at the SWG.

**Never treat "no proxy log" as "no data leaving."** A private cross-account transfer can require equivalent data egress policy treatment.

### 26.2. Control architecture

~~~mermaid
flowchart TD
    SRC[("Restricted dataset")] -->|"Approved DB/storage read"| JOB["Kubernetes analytics job"]
    JOB -->|"Private HTTPS endpoint"| EP["Cloud private service endpoint"]
    EP --> ACCOUNT["Cloud destination account"]
    JOB -. "Workload identity/Pod/namespace" .-> DET["Security detection"]
    SRC -. "Object/DB access audit" .-> DET
    EP -. "Cloud network logs" .-> DET
    ACCOUNT -. "Cloud account/object audit" .-> DET
    IAM["IAM + resource policies"] -. "Restrict account/resource/action" .-> EP
    NET["CNI/NetworkPolicy/cloud firewall"] -. "Constrain permitted paths" .-> JOB
    DET --> SOC["Triage and approved response"]
~~~

### 26.3. Potential gaps

| Layer | Gap | Remediation |
|---|---|---|
| IAM | Service account holds write rights outside allowlist | Least-privilege roles/resource policies |
| Cloud account | Unapproved cross-account target | Account/organization restrictions, audits |
| Network | Private endpoint path sits outside SWG | Private path inventories/flow telemetry |
| Kubernetes | Broad workload egress policy | NetworkPolicy/CNI and egress gateways as supported |
| Data | Dataset exported without owner approval | Data access/export authorization |
| Detection | Measuring only public outbound TCP/443 | Correlate cloud API/storage audits |
| Governance | IaC changes roles without review | Change approvals, policy-as-code, drift monitoring |

### 26.4. Verification criteria

1. The workload reads only authorized datasets.
2. Writes target only **approved accounts/buckets/containers**.
3. Every cross-account grant has owner/approval and auditing.
4. NetworkPolicy and cloud network rules show enforcement evidence.
5. Positive backup/ETL workflows continue running.
6. Negative tests to unapproved accounts are rejected by IAM/resource policy.
7. Logs record **object/action/identity** even while payloads stay encrypted.

### 26.5. Lesson

**Data exfiltration does not have to leave the cloud over the Internet.** Cloud cross-account transfers, SaaS integrations, and private endpoints must still be evaluated for data permissions, auditing, and recipients.

## 27. Safe test matrix for HTTPS exfiltration detection

**Scope:** use only **lab networks, synthetic files, fake identities, test SaaS tenants, and organization-controlled cloud accounts**. Never use real personal data or real secrets; never craft exfiltration payloads toward third-party accounts; never flood, scan, or overload proxies. Policy bypass scenarios are **controlled simulations or tested on authorized lab paths**, never on unauthorized production.

### 27.1. Test cases

| ID | Scenario | Expected outcome |
|---|---|---|
| T-01 | Valid user uploads Public report to enterprise SaaS tenant | Allow; policy decision and audit accurate |
| T-02 | Valid backup job pushes large volume to approved backup account | Does not alert as exfil solely on volume |
| T-03 | Developer uploads large build artifact to approved registry | Role/process baseline avoids false positive |
| T-04 | HR user sends synthetic Restricted file to unapproved test account | DLP/policy blocks or alerts as designed |
| T-05 | Upload small synthetic secret marker to unapproved account | Data classification outweighs byte threshold |
| T-06 | High-volume user upload without classification source | Alert states limitations; never concludes Restricted |
| T-07 | NetFlow record has high bytes with unknown direction | Never calls bytes confirmed upload |
| T-08 | Same session logged at proxy and firewall | Deduplicated/correlated, not double-counted |
| T-09 | Many clients share one NAT IP | Attribution uses source mapping/identity, not one user |
| T-10 | Trusted SaaS domain with personal tenant | Tenant-aware policy detects when evidence exists |
| T-11 | Same trusted domain to enterprise-approved tenant | Allowed by policy; does not block whole provider |
| T-12 | SaaS external share link flipped from private to public in test tenant | SaaS audit detects despite low egress bytes |
| T-13 | SaaS-to-SaaS integration granted access to sample file | API/integration audit provides coverage |
| T-14 | Unapproved OAuth app granted test data access | Governance/alert logs risky grant |
| T-15 | HTTPS flow bypassing controlled proxy in lab | Firewall/endpoint telemetry detects out-of-policy path |
| T-16 | TCP 443 to unapproved destination | Egress enforcement denies at designated layer |
| T-17 | UDP 443/HTTP/3 to approved test endpoint | Sensor coverage and protocol classification recorded |
| T-18 | HTTP/2 multiple requests on one TLS session | Never assumes 1 flow = 1 uploaded object |
| T-19 | HTTP/3/QUIC connection migrates path in lab | Collector attribution and limitations recorded |
| T-20 | TLS 1.3 passive sensor sees no server certificate | Never claims cert observed from ciphertext |
| T-21 | Client uses ECH when test environment supports it | Detection does not depend on visible true SNI |
| T-22 | TLS inspection enabled for approved test app | HTTP metadata logged per policy and privacy |
| T-23 | Certificate/pinning test app incompatible with inspection | Exception handled/recorded; TLS verification stays enabled |
| T-24 | TLS-inspection-exempt traffic runs test data upload | Endpoint/SaaS audits provide compensating telemetry |
| T-25 | Spoofed/mismatched HTTP Content-Type on test file | MIME not used to infer sensitivity |
| T-26 | App-layer encrypted file before TLS in test | DLP logs visibility limit; never fabricates plaintext inspection |
| T-27 | New endpoint process accesses synthetic files with outbound flow | Correlation raises priority yet requires owner/approval |
| T-28 | Endpoint EDR raises no error yet out-of-policy personal upload occurs | DLP/tenant signals still detect |
| T-29 | Endpoint lacks DLP agent | Coverage gap reported; never concludes zero transfers |
| T-30 | DNS query for unfamiliar name without outbound connection | Never concludes transfer succeeded |
| T-31 | HTTPS flow lacks DNS log due to proxy-side resolution | Correlates right proxy/DNS sources |
| T-32 | DoH/DoT from managed and approved app | Not automatically flagged malicious |
| T-33 | Unapproved resolver appears in lab | Resolver governance/logs detect |
| T-34 | Low-reputation SaaS domain yet valid test account/flow | Human review avoids false positive |
| T-35 | Cloud Kubernetes Pod calls approved external API | NetworkPolicy/egress gateway enforces right route |
| T-36 | Kubernetes Pod tries out-of-allowlist egress in lab | CNI/cloud policy blocks or logs event |
| T-37 | hostNetwork Pod differs from normal Pod on egress | Host firewall/coverage tested separately |
| T-38 | IPv4 policy blocks while IPv6 test route unconfigured | Dual-stack gap detected and fixed |
| T-39 | Cloud function/serverless test copies to approved storage account | Cloud API audit attributes service identity |
| T-40 | Cloud workload tries writing sample object to unapproved cross-account target | IAM/resource policy rejects without relying on SWG |
| T-41 | Application DB user exports large records in lab | Data access/export alert carries context |
| T-42 | Database export has no matching HTTPS flow | Never concludes exfil from isolated data-access event |
| T-43 | Approved high HTTPS upload during financial close | Baseline/ticket avoids unnecessary alert |
| T-44 | Synthetic Restricted upload to exact approved partner account | Conditionally allowed and audited, not blanket-blocked |
| T-45 | High-risk IdP/MDM state coincides with transfer | Priority increases based on evidence quality |
| T-46 | New policy causes false positive on backup job | Rollback/narrow exception; negative controls verified intact |
| T-47 | SaaS audit API arrives delayed relative to proxy logs | Correlation handles late events and updates cases |
| T-48 | Proxy, firewall, app, and DB clocks skewed in lab | Normalization/time skew detected |
| T-49 | SWG sees only unencrypted-tunnel CONNECT | Never fabricates HTTP method/file evidence |
| T-50 | Direct private endpoint transfer outside Internet proxy | IAM/cloud account/resource audit detects |

### 27.2. Evidence structure for a test

A passing case should retain:

1. **Test case ID, authorized scope, environment, and owner**.
2. Redacted identity; endpoint/workload and posture.
3. Source data: **test resource ID, classification**, and ticket.
4. Destination: **FQDN/IP/service, verified account/tenant**.
5. Protocol: TCP/TLS, UDP/QUIC, HTTP version as observable.
6. Network: directional bytes, NAT mapping, proxy/egress path.
7. Application: file/share/object event and request status where available.
8. Decision: allow/alert/block/unknown at the exact PEP.
9. Expected/observed results, policy version, and source limitations.
10. Zero passwords, access tokens, real PII, private keys, or real document contents.

### 27.3. Positive tests matter as much as negative tests

If a detector blocks every large upload, it can break backups, report distribution, and build releases. Test suites must confirm **authorized transfers keep working** per policy while out-of-scope destinations/accounts are rejected where enforcement exists.

### 27.4. Testing with synthetic files

Example synthetic metadata without real personal information:

~~~json
{
  "test_case": "T-04",
  "file_id": "synthetic-doc-restricted-001",
  "classification": "Restricted",
  "content_type": "synthetic-data-only",
  "actual_personal_data": false,
  "approved_destination_account": "enterprise-test-tenant",
  "attempted_destination_account": "unapproved-test-tenant",
  "expected_policy_decision": "block-or-alert-as-designed",
  "test_data_owner": "lab-security-team"
}
~~~

You do not need real credential samples or customer payloads to test policies. **Synthetic labels and test tenants** suffice to verify detection/PEP logic. For classifiers requiring content inspection, use **organization-approved test patterns** containing no real data.

### 27.5. Test stop criteria

Halt and notify the owner when:

- Test traffic unexpectedly reaches an IP/account outside the lab.
- Evidence shows DLP/EDR collection captured real data.
- Policy changes disrupt production users/workloads.
- Conditions exceed authorized scope.

**The goal is testing defenses, not proving data can be smuggled out via evasion tricks.**

## 28. Troubleshooting, tuning, and reducing false positives

### 28.1. Alert fires yet no HTTP upload is seen

Check:

- The sensor sees only **TLS/NetFlow** and lacks HTTP methods/payloads.
- The TLS session uses **HTTP/2, HTTP/3, WebSockets, or an opaque tunnel**.
- The proxy lacks L7 logging enabled or uses log sampling.
- The endpoint app took a path bypassing the SWG.
- The event reflects only **connection established**, without completed object/upload audits.

Never record **"HTTP POST confirmed"** from outbound TCP 443 alone.

### 28.2. Large upload yet business owner says it is valid

Verify:

1. **User/service identity** matches the exact app owner/automation.
2. Data is permitted for export; source and destination account are listed.
3. The transfer has a ticket/contract/approved workflow.
4. Schedule, process/endpoint, and volume match baseline.
5. No unauthorized external sharing policy occurred post-upload.

If valid, create a **specific exception by owner/app/account/time/risk** or adjust the baseline rather than disabling DLP across the entire provider domain.

### 28.3. Large flow yet small proxy bytes

Possible reasons:

- Two sensors measure different directions or time windows.
- Traffic skipped the proxy, or multiple requests shared one connection.
- Firewall flows include retransmissions/TLS overhead.
- NAT/session mappings or sampling did not match.
- Proxy request bytes count only HTTP bodies or single-request contents.

Normalize **units, field semantics, capture locations, and timelines** before evaluating.

### 28.4. DNS log has domain yet no flow

The domain may have been resolved without the client connecting, the request was blocked, DNS responses were cached/proxied differently, or the system performed speculative prefetching. **A DNS query does not confirm a data transfer.**

### 28.5. DLP content classifier does not match

Check:

- Does the file have the right label or data-classification source?
- Does the sensor actually **see the payload**?
- Was the file app-encrypted, compressed/streamed, or transformed?
- Does the classifier support the file type/size/encoding?
- Were endpoint agents or SaaS API permissions lost?

Never compensate by fabricating **content classification** from file size or filename.

### 28.6. No alerts on cloud workloads

Check:

- Does workload traffic take **NAT, private endpoints, egress gateways, or SaaS-to-SaaS**?
- Are CNI/NetworkPolicy logs and cloud resource audits present?
- Are workload identity/account fields sent to SIEM?
- Do cloud API logs capture **write/copy/export operations**?
- Are there ingestion delays, event sampling, or retention gaps?

Never claim zero leaks solely because the **employee SWG** saw no traffic.

### 28.7. False positives and false negatives

| Issue | Example | Improvement |
|---|---|---|
| **False positive** | Dev uploads large release artifact | Baseline by app/service account/registry |
| **False positive** | Quarter-end valid export | Seasonal workflows + approved tickets |
| **False positive** | CDN/destination rotated IPs | Inventory/reputation context, DNS/TLS data |
| **False negative** | Small secret sent to personal account | Data sensitivity/endpoint DLP |
| **False negative** | SaaS-to-SaaS copy | SaaS integration audits |
| **False negative** | Traffic bypasses proxy via IPv6 | IPv6 route/firewall inventories |
| **False negative** | App-level encrypted payload | Source file labels + data access audits |
| **False negative** | Workload uses private cloud endpoint | Cloud IAM/object audits |

### 28.8. KPIs for tuning

- **Alert precision** across reviewed cases, by detector and user cohort.
- **True-positive confirmation rate** with evidence quality tags.
- **Time to detect (MTTD)** and **time to contain (MTTC)**.
- **False-positive business cost**: erroneous blocks, wasted user/SOC time.
- **Coverage**: endpoint DLP, managed proxies, cloud audits, tenant-aware monitoring.
- **Unknown destinations/unknown identities/unknown byte direction**.
- **Policy bypass exposure**: proxy/IPv6/host/cloud paths lacking coverage.
- **Exception counts and durations**, plus sensitive data under exceptions.
- **Data owner sign-offs** and effectiveness of source object authorization.

### 28.9. Privacy and model governance

If using anomaly models or machine learning, document **features, training windows, drift, false-positive evaluation, decision thresholds, and bias/seasonality**. Decisions affecting users require **human oversight** and explainability; never trigger severe actions solely from an opaque score.

## 29. Review questions and design exercise

### Question 1 – Why does valid HTTPS not prove a transfer is authorized?

**Hint:** TLS protects the connection yet does not confirm the user is authorized to move which data to which account.

### Question 2 – Can NetFlow/IPFIX read filenames and HTTPS payloads?

**Hint:** No. Flows typically show IP/port/bytes/time; endpoints, authorized proxies, or SaaS audits are required.

### Question 3 – Why does TLS 1.3 affect server certificate visibility at passive IDS?

**Hint:** Certificate handshakes are encrypted under TLS 1.3, not exposed in cleartext by default like some TLS 1.2 captures.

### Question 4 – How does ECH change reliance on SNI?

**Hint:** The true hostname can be hidden; outer SNI is not necessarily the final application destination.

### Question 5 – Is an HTTPS flow with high `bytes_client_to_server` necessarily a sensitive file upload?

**Hint:** Cannot tell yet; HTTP/app/file data, baselines, and destination authorization are needed.

### Question 6 – Why do cloud provider domain allowlists fail to distinguish accounts?

**Hint:** Multiple tenants/accounts share the same domain/IP; tenant-aware controls/SaaS audits/DLP are needed.

### Question 7 – Why are HTTP CONNECT proxy logs insufficient to reveal PUT/POST?

**Hint:** CONNECT may create only a TLS tunnel; the proxy does not terminate/decrypt inner requests.

### Question 8 – How should data access logs and outbound flows be correlated?

**Hint:** Match identity/process/time window, data classification, destination account, and request IDs; note correlation alone does not prove the exact same file.

### Question 9 – Why must a small file containing a secret still trigger an alert?

**Hint:** Impact from data sensitivity outweighs upload volume.

### Question 10 – What are the primary risks of TLS inspection?

**Hint:** Privacy, private CA trust, certificate pinning/mTLS, latency, data residency, and app-encrypted content.

### Question 11 – Which protocol is HTTP/3 typically associated with?

**Hint:** QUIC usually over UDP, though do not assume all UDP 443 is HTTP/3.

### Question 12 – Why does absence of DNS logs not prove absence of HTTPS connections?

**Hint:** Cached DNS, proxy-side resolution, DoH/DoT, direct IPs, or telemetry gaps.

### Question 13 – What is a visibility gap in Kubernetes?

**Hint:** CNI/hostNetwork/NAT/private endpoints can bypass employee SWGs; dedicated cloud/workload logs are needed.

### Question 14 – How does a SaaS target sharing the domain yet using a personal account change the decision?

**Hint:** Data can leave the authorized enterprise tenant even while the provider remains trusted.

### Question 15 – Is a database EXPORT event alone enough to confirm exfiltration?

**Hint:** No. You must see where exported data went, transfer completion, and business permissions.

### Question 16 – Why can auto-blocking from a single volume anomaly be dangerous?

**Hint:** Valid backups/releases can be huge; risking availability loss and false positives.

### Question 17 – When flow and proxy logs disagree on bytes, what causes should be checked?

**Hint:** Direction, request/body semantics, sampling, retransmissions, NAT, compression, and capture timing.

### Question 18 – During an investigation, what three conclusion tiers must be separated?

**Hint:** Suspicion from signals, transfer completed per evidence, and which unauthorized data was actually impacted.

### Question 19 – Why do cloud private endpoints still fall within data egress scope?

**Hint:** Cross-account copies can move data outside the organization without traversing the public Internet.

### Question 20 – Which evidence requires privacy protection?

**Hint:** User/device IDs, browsing/upload activity, filenames/labels, request metadata, tenants/accounts, and DLP matches.

### Comprehensive design exercise

A company has **1,000 endpoints**, two Kubernetes regions, enterprise SaaS storage, cloud object storage, and HR/Finance/Engineering systems. Users work from the office, VPN, and ZTNA. Workloads use both NAT Internet and private endpoints; the business wants to detect **Confidential/Restricted data leaving via HTTPS** without disrupting backups/builds and without forcing decryption of all HTTPS.

Perform the following:

1. Draw **data source → endpoint/workload → DNS/proxy/egress gateway → destination** and trust boundaries.
2. Inventory **user roles, devices, processes, workloads, source data classes, approved tenants/accounts, and egress paths**.
3. State exactly **which flow/TLS metadata is visible and invisible** under TLS 1.3, ECH, and QUIC.
4. Design routing/effective egress controls for endpoints, on-prem servers, Kubernetes Pods, hostNetwork, and cloud private endpoints.
5. Design coordinated **endpoint DLP + proxy/SWG + SaaS API/CASB + database/object audits**.
6. Build an upload permission matrix for HR, Finance, Developer, Backup service, and Contractor by classification and account.
7. Define **correlation keys** across IdP, device, process, DB access, flow, proxy request, and SaaS object events.
8. Design **baselines** by role, process, destination, and seasonality rather than a global threshold.
9. Describe a **risk scoring rule** incorporating data sensitivity, destination tenant, endpoint risk, and workflow exceptions.
10. Explain **false positives** for builds/backups and **false negatives** for small secrets.
11. State conditions where TLS inspection helps vs when pass-through with compensating controls is needed.
12. Design policies for **HTTP/3/QUIC, IPv6, DoH/DoT, and direct routes** without assuming every flow can be decrypted.
13. Show how to detect **personal SaaS accounts** sharing the enterprise tenant's domain.
14. Design cloud IAM/resource controls blocking unlisted **cross-account object writes**.
15. Build **at least 15 positive/negative tests** using synthetic data, never real PII.
16. Build a **triage → confirmation → containment → impact assessment → recovery** runbook noting evidence limitations.
17. Set KPIs: detection coverage, precision, MTTD/MTTC, source/data attribution, and exception expiry.
18. Define **privacy/retention policies and human-review gates** before acting on accounts/users.

**Acceptance criteria:** the system detects or blocks **genuinely unauthorized transfers** via multi-layered signals, keeps legitimate business running, and clearly separates **network metadata, upload completion, data classification, account ownership, and application authorization**.

## 30. Key takeaways

- **HTTPS/TLS protects the transport channel, not data-transfer authorization.** A connection with valid TLS can still be abused to send data outward.
- **Data exfiltration must be evaluated by data, principal, recipient, purpose, and permissions**, never port 443 or total bytes alone.
- **Flow/NAT logs provide network metadata**; passive TLS sensors do not automatically see HTTP payloads. TLS 1.3, ECH, HTTP/2, and QUIC also affect field coverage.
- **Forward proxies running only CONNECT tunnels do not automatically know HTTP methods/files**; TLS inspection increases visibility yet requires privacy, certificate validation, and compatibility reviews.
- **Endpoint EDR/DLP, proxies/SWGs, DNS, cloud storage audits, SaaS/CASB, and applications** supply different evidence fragments requiring accurate user, workload, and time-window correlation.
- **Trusted cloud providers/domains do not mean approved destination accounts/tenants**; personal SaaS tenants and external shares require dedicated controls.
- **Data sensitivity outweighs volume**: one small secret can be more severe than an approved large backup.
- **Baselines must follow role, app, process, destination, schedule, and approvals**, never one global byte threshold for all workloads.
- **Risk scores prioritize investigations rather than judging intent**; never guess missing fields or double-count the same event.
- **Egress coverage must include TCP/HTTPS, HTTP/3/QUIC, IPv6, direct proxy bypasses, Kubernetes/hostNetwork, cloud NAT, and private endpoints** per real topology.
- **Private cloud cross-account and SaaS-to-SaaS transfers are also outbound data paths**, even without touching the employee Internet proxy.
- **DLP does not replace IAM and business authorization at data sources**; restrict exports/reads and validate recipients.
- **Containment requires evidence, authority, and impact assessment**, preserving logs while avoiding deleting data or accessing external assets without authorization.
- **Testing with synthetic data and lab accounts** must cover both valid allows and out-of-policy denies without using real customer data or secrets.
- **An alert confirms only suspicion**, whereas conclusions about completed transfers and impacted data require independent evidence with explicitly documented limitations.
