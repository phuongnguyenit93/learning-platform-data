# Certificate Transparency

## Learning objectives

After this lesson, you can:

- Explain Certificate Transparency (CT) and the roles of certificate authorities (CAs), log operators, monitors, and auditors.
- Describe how Signed Certificate Timestamps (SCTs) and Merkle tree structures support verifiable certificate logging.
- Understand what domain information can appear publicly in CT logs and the limitations of this data.
- Perform passive discovery for domains within authorized scope, normalize results, and link them to the asset inventory.
- Distinguish logged certificates from active hostnames or deployed services.
- Triage alerts, verify anomalous certificates, and build a continuous monitoring workflow.

## 1. What is Certificate Transparency?

**Certificate Transparency (CT)** is a mechanism for publicly logging and verifying TLS certificate issuance. Certificates and precertificates are submitted to publicly auditable CT logs. Logs are designed as append-only structures: recorded entries cannot be silently altered or deleted without exposing inconsistencies upon cryptographic verification.

CT helps operators, domain owners, browsers, and monitors detect certificates issued for their domains, even if they did not directly request issuance. This mechanism increases transparency across the public certificate issuance ecosystem.

Before CT, domain owners struggled to know fully which certificates a CA had issued for their domains. A misissued or unauthorized certificate could exist without immediate detection by the owner. CT creates a public data source for auditing and alerting.

CT does not replace CAs, TLS, hostname validation, or key management processes. It adds observability and verifiability to certificate issuance. A certificate's presence in a log does not automatically prove a website is secure, a hostname is active, or the certificate has been deployed.

### 1.1. Why is CT important for attack surface?

TLS certificates typically contain domain names in Subject Alternative Name (SAN). When a certificate is written to a CT log, those domain names can become public information. An organization may discover domains of APIs, test environments, administrative portals, or newly created services not yet in the asset catalog.

CT is therefore a useful passive discovery source:

- Detect new hostnames included in certificates.
- Find subdomains not yet updated in the inventory.
- Identify newly issued certificates for sensitive domains.
- Detect signs of out-of-process or unauthorized certificate issuance.
- Track attack surface changes without sending requests to target servers.

A domain appearing in CT logs is merely a lead. Verify ownership, DNS status, environment, owner, and purpose before treating it as an active asset.

## 2. Components in the CT ecosystem

| Component | Role | What to understand |
|---|---|---|
| Certificate Authority (CA) | Validates requests and issues certificates | CAs are responsible for following issuance procedures and submitting certificates or precertificates to logs per applicable policy |
| CT log | Receives and records certificates or precertificates | Logs publish received entries, providing timestamps and cryptographic proofs |
| Signed Certificate Timestamp (SCT) | Signed promise that the log received an entry for inclusion within a specified timeframe | SCT is proof of a logging promise, not necessarily proof that the entry is already incorporated into the log tree |
| Monitor | Watches logs for certificates related to domains or organizations | Domain owners use monitors to detect new and anomalous certificates |
| Auditor | Inspects logs and consistency proofs | Auditors can verify inclusion proofs and consistency proofs |
| Browser / relying party | Enforces trust policies and checks certificates per ecosystem rules | Some browsers require public certificates to meet corresponding CT policies |

CT logs are typically operated by independent organizations. Different logs may have different operational policies, acceptance statuses, and retention periods. When building a monitoring workflow, know which log sources are used, which logs are active, and what monitor coverage looks like.

## 3. Certificates, precertificates, and SCTs

### 3.1. TLS certificates

An X.509 certificate binds a public key to an identity or hostname following CA procedures. Key fields to review include:

- Subject and Subject Alternative Name (SAN).
- Issuer, i.e., the CA that signed the certificate.
- Serial number and fingerprint.
- Validity start and end timestamps.
- Public key and signature algorithm.
- Key Usage and Extended Key Usage.
- CT-related extensions if present.

For hostname discovery, SAN is usually the most important field. A certificate can contain many DNS names. Thus, a single issuance can introduce multiple new domain names into CT data.

### 3.2. Precertificates

In the CT workflow, a CA may submit a precertificate to logs prior to issuing the final certificate. A precertificate is a special certificate format used to log intent to issue. It has structures and extensions supporting the CT process, including the CT poison extension per the relevant CT mechanism.

After receiving appropriate SCTs, the CA can finalize the certificate per issuance procedures. Both the precertificate and final certificate may appear in public data. When compiling statistics, avoid counting them as two independent hostnames if they represent the same issuance event.

### 3.3. Signed Certificate Timestamp (SCT)

An SCT is a log-signed message containing information such as log ID, timestamp, and data necessary to identify the entry committed for logging. An SCT demonstrates that the log received the entry and committed to incorporating it within the applicable Maximum Merge Delay (MMD).

SCTs may be delivered to clients or embedded using supported methods, such as:

- Embedded inside a certificate extension.
- Sent during the TLS handshake via the corresponding extension.
- Provided via OCSP stapling in supporting configurations.

Specific delivery methods depend on protocol versions and deployment ecosystems. When inspecting, read the SCT from the correct location and verify the signature using the log's corresponding public key.

**Key takeaway:** An SCT is proof of a log's commitment, not standalone proof that the certificate has been deployed on a server or that the hostname is active.

## 4. Merkle trees and log verifiability

CT logs use a Merkle tree structure to support verifying data integrity and consistency.

In this model:

1. Each entry is hashed into a leaf hash.
2. Leaf hashes are combined in a tree structure to produce a root hash.
3. The log signs information about the tree state, commonly called a Signed Tree Head (STH).
4. Auditors can request an inclusion proof to verify an entry exists in the tree.
5. A consistency proof verifies that a new tree extends an old tree without altering previously recorded entries.

~~~text
Certificate / Precertificate
          |
          v
      CT Log Entry
          |
          v
        Leaf hash
          |
          v
     Merkle tree
       /     \
   Hash      Hash
    |          |
   ...        ...
       \     /
        Root hash
            |
            v
       Signed Tree Head
            |
      +-----+------+
      |            |
      v            v
 Inclusion     Consistency
   proof          proof
~~~

An inclusion proof answers the question "is this entry in the log tree at the stated tree state?". A consistency proof answers "does the new tree preserve all entries of the old tree?".

This mechanism helps detect logs presenting inconsistent views to different parties or silently rewriting history. Nevertheless, monitors still need to pull data from trusted logs, verify signatures, and retain evidence per procedure.

## 5. What information do CT logs expose?

A CT entry can provide data about a certificate or precertificate, including:

- DNS names in SAN.
- Subject and issuer.
- Serial number, issuance time, and validity period.
- Public key and algorithm details.
- Indicator of precertificate or final certificate.
- SCT, log ID, and related timestamp.
- Certain other extensions present in the certificate.

CT logs are not a complete asset management database. They do not necessarily indicate which IP address a hostname points to, which cloud account hosts the server, whether the service is running, or who the owner is.

### 5.1. Sensitive domain names may be exposed

Names in SAN can reveal how an organization structures naming and system segmentation, for example:

- `api.example.com`
- `admin.example.com`
- `staging.example.com`
- `vpn.example.com`
- `internal-portal.example.com`

These names are illustrative examples. A name containing "admin", "staging", or "internal" does not prove the service is reachable from the Internet or contains vulnerabilities. They are solely signals for owners to verify.

Organizations should treat hostnames placed into public certificates as observable information. Do not put secrets, tokens, customer IDs, sensitive project names, or personal data into domain names and certificate fields.

### 5.2. Wildcard certificates

A wildcard certificate like `*.example.com` can cover multiple single-level subdomains per TLS hostname validation rules. This wildcard does not implicitly cover `example.com`, nor does it cover multi-level names like `a.b.example.com`.

A wildcard entry is valuable for discovery yet does not reveal all specific hostnames in use. Check DNS and inventory to identify concrete hostnames.

### 5.3. CT does not contain the entire attack surface

CT primarily reflects logged certificates. It does not encompass every organizational asset or endpoint. The following assets may not appear:

- Hostnames using only internal certificates or private PKI.
- Services not using public TLS certificates.
- Domains that have never been issued a certificate.
- Cloud resources with only private addresses or internal service discovery.
- Endpoints or APIs running under a known hostname without a new certificate.

Not finding a hostname in CT does not prove that hostname does not exist. CT is one data source within a multi-source inventory process.

## 6. Controlled discovery scope

Before searching CT logs, clearly define which domains the organization is authorized to monitor. This is a mandatory step to avoid collecting or processing out-of-scope information.

Scope should specify:

- Root domains owned or authorized for management by the organization.
- Sub-domains, brands, subsidiaries, or post-acquisition domains under monitoring responsibility.
- Vendor or partner domains only when explicitly authorized.
- Excluded domains or those with disputed ownership.
- Owners responsible for verifying each result.
- Data sources and retention duration per organizational policy.

Do not infer testing permission simply because a domain appears in CT logs. Public data does not equate to authorization to test the corresponding systems.

### 6.1. Building a root domain list

Start with a list of confirmed domains from the organization's inventory, DNS ownership, registrars, or domain management records. For each domain, record:

| Field | Example content |
|---|---|
| Root domain | `example.com` |
| Legal / business owner | Domain-owning unit |
| Technical owner | DNS or platform team |
| Scope status | In scope / excluded / pending verification |
| Delegated zones | Zones delegated for management |
| Approved sources | Permitted CT logs or monitoring services |
| Last verified | Date ownership was most recently verified |

### 6.2. Distinguishing root domains from strings sharing suffixes

When checking whether a hostname belongs to a domain, compare along DNS label boundaries. For example, `api.example.com` belongs to `example.com`; `example.com.attacker.invalid` and `notexample.com` do not belong to `example.com`.

Do not use simple substring matching to conclude ownership. When automating, use a hostname parsing library or check dot-delimited suffixes and handle the Public Suffix List appropriately.

### 6.3. Passive discovery

CT discovery can be performed via lookup interfaces or APIs of CT data providers. Queries should target only domains on the approved list.

The example below illustrates querying an organization-owned domain via a public lookup service. Replace `example.com` with a domain confirmed to be in scope:

~~~bash
curl -fsS 'https://crt.sh/?q=%25.example.com&output=json' \
  | jq -r '.[].name_value' \
  | tr '\r' '\n' \
  | awk 'NF' \
  | sort -fu
~~~

This command only queries public CT data. It does not send requests to returned hostnames and does not verify whether services are running. Lookup services may enforce rate limits, change formats, or have indexing delays; comply with terms of use and avoid unnecessary bulk querying.

For enterprise environments, prioritize organization-approved monitors or APIs capable of storing provenance, timestamps, and query history. Results should be kept in an access-controlled inventory store.

## 7. Normalizing and sanitizing CT results

CT data may contain multiple names in one SAN field, duplicate lines, wildcards, uppercase names, trailing dots, or internationalized names. Normalize before comparing and linking.

### 7.1. Hostname normalization

Common steps:

1. Split each DNS name in SAN, including when a single field spans multiple lines.
2. Trim leading/trailing whitespace and newline characters.
3. Convert ASCII letters to lowercase.
4. Handle trailing FQDN dots consistently.
5. Retain wildcard indicators rather than stripping them immediately.
6. Convert or record IDNs in both Unicode and Punycode forms to avoid comparison mismatches.
7. Validate DNS hostname syntax before entering into inventory.
8. Verify whether the domain falls within approved scope.

Preserve both the raw value and normalized value. Raw values aid source investigation; normalized values support reconciliation and deduplication.

### 7.2. Handling wildcards

Keep wildcards as a distinct record type. Do not expand `*.example.com` into guessed hostnames because CT does not reveal which concrete hostnames exist.

Wildcard certificates may be legitimately used across multiple services. Owners must determine usage scope, private key storage locations, and certificate distribution. If the same private key is shared across multiple workloads, a compromise on one workload can affect other services.

### 7.3. IDN and Punycode

Internationalized domain names may appear in Unicode or Punycode starting with `xn--`. Both representations can refer to the same hostname. During normalization, apply appropriate IDNA rules and store both forms to assist operators.

Unicode names can contain characters visually resembling Latin letters yet having different code points. Do not evaluate solely by eye. If a hostname contains unusual or confusable characters, escalate to the owner for verification and record the encoded form.

### 7.4. Deduplication

A hostname may appear across many certificates, many CT logs, or both precertificates and final certificates. Deduplicating hostnames does not mean deleting issuance history.

Maintain two data layers:

- **Asset view:** each normalized hostname is an asset or candidate asset with an owner and status.
- **Certificate event view:** each certificate issuance or log event is a separate event with serial, issuer, fingerprint, timestamp, and log source.

Precertificate and final certificate events can be linked using matching fields such as issuer, serial, SAN, public key, and timestamps. Do not assume all sources use identical representations.

## 8. From CT entry to asset inventory

CT creates only candidate assets. Cross-check with other sources to determine whether the hostname belongs to the organization, is active, and has an owner.

### 8.1. Linking with other data sources

Reconcile with:

- Domain catalogs and DNS zones managed by the organization.
- DNS records and DNS change history.
- Cloud inventory, load balancers, CDNs, and ingress controllers.
- API gateways, service catalogs, and application inventories.
- CMDB, owner registries, and change records.
- Certificate management platforms or internal certificate stores.
- Issuance records, tickets, and CA approval workflows.

Use only approved data sources and access permissions. If network activity verification is needed, follow separate testing procedures and scope; CT discovery itself requires neither port scanning nor accessing hostnames.

### 8.2. Recommended asset statuses

| Status | Meaning | Action |
|---|---|---|
| Confirmed | Owner confirms the hostname belongs to the organization and is managed | Attach owner, environment, and related systems |
| Approved new | New hostname has an approved change or certificate request | Monitor post-issuance and update inventory |
| Pending verification | Owner or usage status is undetermined | Route to owner/domain team for verification |
| Unknown issuance | No matching request or approval found | Open investigation, check CA and pipelines |
| Retired | Asset is decommissioned yet certificate still appears in history | Check DNS, revoke certificate if needed, and close inventory per procedure |
| Third-party | Domain belongs to a vendor or partner | Record relationship and authorization basis; do not test unilaterally |

### 8.3. Recommended data fields to store

| Field | Purpose |
|---|---|
| Normalized hostname | Asset reconciliation key |
| Original SAN value | Raw provenance evidence |
| Root domain / scope ID | Link to approved scope |
| First seen / last seen | Track first and most recent appearances |
| Certificate fingerprint | Certificate identifier |
| Serial number | Reconcile against CA and issuance records |
| Issuer | Identify CA |
| Not before / not after | Validity period |
| SCT timestamp / log ID | CT source and timestamp |
| Entry type | Precertificate or certificate |
| Owner / environment | Accountability and asset context |
| Verification status | Verification state |
| Change / ticket reference | Link to change process |

Retain provenance and collection timestamps so conclusions can be reproduced. Do not keep only the final hostname list while discarding underlying certificate data.

## 9. Analyzing and triaging alerts

A CT monitor can generate alerts when new certificates appear for monitored domains. Alerts should be triaged based on evidence, not solely on hostname strings.

### 9.1. Common legitimate cases

- Platform team issues certificates for a new service per an approved ticket.
- CA reissues certificates due to renewal or algorithm change.
- Wildcard certificate issued under certificate management procedures.
- CDN or provider certificate issued for a registered custom domain.
- Both precertificate and final certificate appear in CT logs.
- Legacy certificates remain in logs after the hostname or service was retired.

These cases still require reconciling issuer, SAN, timing, and tickets for confirmation.

### 9.2. Signals requiring early verification

- New certificate for a sensitive hostname absent from the inventory.
- Issuer not on the organization's list of used CAs.
- SAN contains an organization domain without a corresponding certificate request.
- Certificate timing or issuance metadata mismatches internal workflows.
- Multiple new hostnames appear in one batch without an approved change.
- Certificate issued for a retired hostname or transferred zone.
- Certificate potentially linked to domain hijacking or misconfigured domain validation.

An unfamiliar issuer does not automatically prove misissuance. The organization may be adopting a new CA, CDN, or vendor certificate management service. Check contracts, configurations, and issuance records.

### 9.3. Distinguishing three scenarios

| Scenario | Meaning | Handling |
|---|---|---|
| Logged certificate not yet deployed | CT has certificate data; no evidence a service uses it | Check tickets, CA, and certificate inventory |
| Legitimately deployed certificate | Hostname, issuer, owner, and timing align with process | Document and close alert per policy |
| Organization-unapproved certificate | May indicate misissuance, process failure, or compromised domain ownership | Investigate immediately with domain owner and CA; evaluate revocation and response |

CT does not conclusively show whether a certificate is installed on a server. Verifying deployment requires other data sources, such as certificate management platforms, load balancer inventory, or operational records.

## 10. Handling anomalous certificates

When an unrecognized certificate is detected, follow these steps:

1. **Preserve evidence:** store CT entry, SCT, log ID, timestamp, SAN, issuer, serial, and fingerprint.
2. **Determine scope:** verify whether the domain is under the organization's management; identify owner and sensitivity level.
3. **Reconcile issuance:** search for related tickets, pipelines, CA requests, certificate manager entries, and DNS changes.
4. **Verify with CA:** contact the CA or provider through authenticated channels to check the issuance request.
5. **Assess usage potential:** check approved inventory sources to determine whether the certificate is deployed, private keys are exposed, or the hostname is hijacked.
6. **Mitigate:** if confirmed misissued or unauthorized, coordinate with CA and domain owner to revoke the certificate, issue a valid replacement, and handle affected keys.
7. **Investigate root cause:** review domain validation, DNS controls, registrar accounts, API credentials, CA procedures, and pipelines.
8. **Update inventory:** record owner, conclusion, actions, timestamps, and incident closure evidence.

Revoking a certificate does not erase historical entries from CT logs. CT is designed to preserve transparency of issuance history. After revocation, update inventory status and monitor deployment of the replacement certificate.

If signs indicate a domain or DNS management account was compromised, activate the corresponding incident response process. Revoking a certificate without restoring domain control may fail to resolve the root cause.

## 11. Building continuous CT monitoring

Periodic monitoring detects new hostnames and certificates earlier than manual ad-hoc queries.

### 11.1. Components of a monitoring workflow

A basic workflow may include:

~~~text
Approved domain inventory
          |
          v
CT log sources / monitor
          |
          v
Certificate event collection
          |
          v
Normalize SAN and deduplicate
          |
          v
Scope and owner matching
          |
          v
Approved issuance check
          |
     +----+----+
     |         |
     v         v
  Expected   Unknown
     |         |
     v         v
 Update      Triage and
 inventory   investigation
                |
                v
        Remediation / close
~~~

### 11.2. Selecting sources and cadence

Dedicated CT monitors, vendor APIs, or public log queries may be used. When selecting, evaluate:

- Coverage of monitored logs and handling of newly added logs.
- Latency from log entry acceptance to monitor detection.
- Search support for wildcards, multi-line SANs, and IDNs.
- Deduplication and correlation between precertificates and certificates.
- API quotas, rate limits, and terms of service.
- Evidence storage, export capabilities, and ticket/alert integration.
- Access control, retention, and protection of collected data.

Cadence should align with domain criticality and operational capacity. Production, authentication, or payment domains may warrant near-real-time alerting via appropriate monitors; less critical domains can be reviewed on a schedule. Do not assume all logs update simultaneously.

### 11.3. Alerting rules

Alerts can be triggered when:

- A new hostname appears within an in-scope domain.
- An issuer or CA is not on the approved list.
- A sensitive hostname receives a new certificate.
- A new certificate cannot be linked to a change ticket or owner.
- A new wildcard certificate appears or is replaced.
- A new certificate appears for a retired or transferred domain.

To reduce false positives, compare against certificate inventory, renewal schedules, CDN providers, DNS changes, and issuance tickets. Alerts should indicate which data failed to match so analysts know the next verification step.

### 11.4. Operational metrics

Useful metrics include:

- Percentage of in-scope domains covered by the CT monitor.
- Number of new hostnames detected per week or month.
- Percentage of new hostnames with an owner and verification status.
- Mean time from SCT/log event to triage.
- Number of events unlinked to change tickets.
- Number of confirmed misissuance or out-of-process issuance cases.
- False alert rate and recurring causes.

Do not use discovered hostname count as the sole indicator of security quality. Rising counts may reflect valid growth, improved visibility, or an uncontrolled change.

## 12. Example: discovering new hostnames via CT

Suppose an organization manages `example.com` with an existing inventory containing `www.example.com`, `api.example.com`, and `login.example.com`.

The monitor detects a new CT entry with SANs:

~~~text
staging-api.example.com
admin-console.example.com
*.services.example.com
~~~

This is illustrative data.

### Step 1: Normalize

Split the three SAN values, lowercase them, keep the wildcard separate, and link them to the root domain `example.com`.

### Step 2: Reconcile inventory

- `staging-api.example.com`: absent from inventory.
- `admin-console.example.com`: no owner recorded.
- `*.services.example.com`: wildcard lacks a certificate management record.

### Step 3: Check change sources

The domain owner checks change tickets, CA requests, CDN configurations, and the certificate manager. If the staging API belongs to a newly approved project, the owner adds it to the inventory. If the admin console has no issuance request, convert it into an alert requiring investigation.

### Step 4: Assess impact

The name `admin-console` suggests an administrative function yet does not prove the hostname is reachable from the Internet. The owner must verify deployment location, access controls, and sensitivity using authorized internal sources.

### Step 5: Close or respond

If the certificate is legitimate, link it to the ticket and update status. If the CA confirms misissuance, coordinate revocation, reissuance as needed, and investigate domain validation root causes. Record evidence so the monitor recognizes similar events in the future.

## 13. Limitations and common pitfalls

### 13.1. Treating CT as a complete domain map

CT only indicates logged certificates. It does not reveal every hostname, DNS record, IP, endpoint, cloud resource, or internal service. Combine with inventory, DNS, cloud discovery, and other sources.

### 13.2. Treating every CT entry as an active hostname

A certificate may be logged without being deployed, a hostname may be retired, or DNS may no longer exist. Verify status through authoritative sources.

### 13.3. Counting precertificate and certificate as two assets

A single issuance can create multiple entries. Keep certificate event history while deduplicating in the asset view.

### 13.4. Searching only exact domain names

Searching only `example.com` may miss subdomains. Conversely, overly broad queries may gather out-of-scope results. Use a confirmed root domain list and validate DNS boundaries.

### 13.5. Treating hostnames with sensitive words as vulnerabilities

Names containing `admin`, `dev`, or `internal` are merely prompts for owner verification. Risk depends on reachability, authentication, authorization, data, and deployment status.

### 13.6. Failing to store source evidence

Keeping only the final hostname may cause investigators to lose issuer, serial, fingerprint, SCT timestamp, and log ID details. Store raw events alongside normalized conclusions.

### 13.7. Not monitoring continuously

One-time queries reflect only a point in time. New domains, certificate renewals, or CA changes may appear afterward. Establish a monitor and an owner-backed triage process.

### 13.8. Ignoring information exposed in SAN

CT logs can expose internal naming conventions or environments the organization prefers not to publicize. Maintain a naming policy, review hostnames prior to requesting public certificates, and avoid embedding sensitive data in names.

## 14. CT discovery implementation checklist

- [ ] List of root domains and delegated zones is confirmed in scope.
- [ ] Each domain has an owner and a process for unowned domains.
- [ ] CT log sources or monitors are approved and provenance is recorded.
- [ ] Queries target only domains within permitted scope.
- [ ] SANs are split, normalized, and handle wildcards and IDNs consistently.
- [ ] Raw data is retained with timestamps, issuer, serial, fingerprint, and log ID.
- [ ] Precertificates and final certificates are linked to prevent double-counting assets.
- [ ] New hostnames are reconciled with DNS, cloud inventory, certificate manager, and change tickets.
- [ ] CT entries are distinguished from active hostnames or deployed certificates.
- [ ] Unapproved alerts have an owner, priority, and triage deadline.
- [ ] Procedures for contacting CAs, revoking certificates, and handling credentials are defined.
- [ ] Monitor includes continuous health tracking, coverage checks, and source error handling.
- [ ] CT data is stored and shared according to internal policy.
- [ ] Sensitive hostnames are reviewed under naming policies and certificate issuance processes.

## Conclusion

Certificate Transparency provides a public data source to observe and verify TLS certificate issuance. For controlled discovery, CT helps detect new hostnames, monitor certificate changes, and spot signs of out-of-process issuance. The value of CT comes from linking log events to domain scope, owners, inventory, change records, and response workflows. A CT entry is evidence of a certificate event; further verification is required before concluding a hostname is active or poses risk. When monitored continuously and handled responsibly, CT becomes a critical source for managing an organization's attack surface.
