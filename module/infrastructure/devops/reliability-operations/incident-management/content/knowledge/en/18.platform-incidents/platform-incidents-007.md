# Analyzing Certificate and Time-Synchronization Incidents

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain PKI, CAs, certificate chains, trust stores, SANs, SNI, EKUs, and mTLS.
- Distinguish expired certificates, not-yet-valid certificates, hostname mismatches, missing intermediates, untrusted CAs, wrong key usages, OCSP/CRL failures, and private key issues.
- Recognize how clock skew, drift, NTP/PTP outages, inconsistent leap smear, or VM pauses break TLS, tokens, Kerberos, signed requests, and log correlation.
- Distinguish the **wall clock** used for calendar timestamps from the **monotonic clock** used to measure elapsed durations.
- Diagnose across multiple vantage points, comparing UTC, actual served certificate chains, issuers, validity windows, trust stores, and TLS handshakes.
- Inspect NTP/chrony/Windows Time and certificates using primarily read-only, authorized observations without exposing private keys.
- Organize Incident Command when certificate or clock errors ripple across ingress, service mesh, APIs, databases, identity, Kubernetes, and external systems.
- Select controlled mitigations: issuing/deploying valid certificates, fixing trust chains, restoring trusted time sources, handling rotations, and controlling failovers.
- Verify recovery via real handshakes, two-way mTLS, tokens/authorization, business transactions, cross-node time alignment, data, and logs.
- Write runbooks, drills, and blameless postmortems to curb recurring incidents from certificate lifecycles and time synchronization.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from **detection, impact triage, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and drills**. Certificates and clocks directly govern TLS, identity, tokens, signatures, consensus, replication, and timeline correlation.

> **Principle:** A certificate can be cryptographically valid yet invalid at the time a client checks it. One machine can show accurate time while another node drifts. A passing TLS handshake does not prove business transactions succeed; an NTP service showing `active` does not prove clocks are synchronized. Verify **certificate identity, validity, trust path, clock source, offset, and user journeys** as separate pieces of evidence.

## 1. PKI and Digital Certificate Model

### 1.1. What Does a Certificate Assert?

A TLS certificate binds a public key to an identity vouched for by a CA or corresponding trust mechanism. When a client connects, it checks:

- The issuer's signature and certificate chain lead to an accepted trust anchor.
- Current time falls inside the certificate's validity window.
- Requested hostname matches Subject Alternative Name (SAN).
- Key Usage and Extended Key Usage (EKU) match intended purpose.
- Signature algorithm, key size, and crypto policy are accepted by the client.
- Revocation/OCSP/CRL requirements per client and system policy.

A certificate does not prove the backend application works, data is accurate, or an endpoint is authorized for every API. It handles identity verification and secure channel establishment.

### 1.2. Core Components

| Component | Role | Common Failures |
| --- | --- | --- |
| **Root CA** | Trust anchor installed/configured in clients | Expired root, removed from trust store, wrong trust anchor |
| **Intermediate CA** | Intermediate CA signing leaf certificates | Missing intermediate, expired intermediate, or client cannot build chain |
| **Leaf/server certificate** | Authenticates hostname/service endpoint | Expired, wrong SAN, wrong EKU, or mismatched private key |
| **Client certificate** | Workload/user identity in mTLS | Expired, issuer untrusted by server, missing `clientAuth` EKU |
| **Private key** | Proves possession of public key | Wrong key, bad file permissions, compromised, or inaccessible |
| **Trust store** | List of accepted CAs/roots | Stale bundle, missing new CA, differing bundles across images/runtimes |
| **CRL/OCSP** | Publishes revocation status | Unreachable, stale, revoked, or fail-closed policy |
| **Certificate manager** | Issues, renews, distributes, and tracks lifecycle | Renewal failure, secret not reloaded, incomplete inventory |

### 1.3. Certificate Chain

~~~mermaid
flowchart TD
    R["Root CA / Trust Anchor"] --> I["Intermediate CA"]
    I --> L["Leaf certificate"]
    L --> E["Server or workload endpoint"]
    C["TLS client trust store"] -. "Must trust anchor" .-> R
    V["Client validation"] --> S["Signature, time, SAN, EKU, policy"]
    E --> V
~~~

Servers typically send the leaf and required intermediates; the root usually sits in the client's trust store. If a server sends only the leaf without intermediates, some clients may reconstruct the chain via caches/AIA or pre-installed intermediates while other clients fail. Never rely on one browser succeeding to claim every runtime gets a complete chain.

### 1.4. Root, Intermediate, and Leaf Have Different Lifecycles

- Root CAs typically carry long lifetimes and distribute via trust stores/OSes/images.
- Intermediate CAs may rotate or change when CA hierarchies update.
- Leaf certificates usually have shorter lifetimes and auto-renew.
- A new leaf may be signed by a new intermediate that some workloads do not yet trust.
- Root rotation requires overlap windows and planned trust-bundle updates.
- An expired certificate and a compromised private key are distinct incident classes requiring different playbooks.

## 2. TLS Handshake and Where Failures Occur

### 2.1. Conceptual Handshake Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Proxy
    participant CA as Trust Store / PKI
    C->>S: ClientHello (SNI, versions, cipher suites)
    S->>C: ServerHello + Certificate chain
    C->>CA: Validate chain, hostname, validity, policy
    C->>S: Finished / key confirmation
    opt mTLS
        S->>C: CertificateRequest
        C->>S: Client certificate + proof of key
        S->>CA: Validate client chain and identity
    end
    C->>S: Encrypted application request
    S->>C: Encrypted response
~~~

TLS 1.3 handshake details differ from TLS 1.2; the diagram illustrates logical steps only. With TLS termination at a CDN/LB/Ingress, clients check the edge/proxy certificate; the proxy may open a separate TLS connection to backends. Always confirm **at which hop TLS terminates** and which certificate is being verified.

### 2.2. Verification Layers

1. **DNS and routes:** did the client reach the intended endpoint?
2. **TCP/transport:** did a connection establish on the port?
3. **SNI:** which hostname did the client send in `ClientHello`?
4. **Certificate chain:** which leaf/intermediates did the server send?
5. **Identity:** does SAN match the hostname/URI identity?
6. **Validity:** does the client's current time fall within `notBefore`/`notAfter`?
7. **Trust:** does the chain reach an accepted trust anchor?
8. **Purpose/policy:** are EKU, key usage, algorithms, and policies valid?
9. **mTLS:** is the client certificate valid and does the server map identity properly?
10. **Application:** do HTTP routes, authorization, and business logic work?

TLS failures in steps 4–8 do not mean DNS or the application is broken. Conversely, a succeeding TLS handshake does not prove authorization and transactions work.

## 3. Identifying Certificate Error Types

| Failure | Common Symptoms | Evidence to Check |
| --- | --- | --- |
| **Expired** | Certificate expired; `notAfter` in the past per client clock | Leaf/intermediate dates, client/server clocks |
| **Not yet valid** | Certificate is not yet valid | `notBefore` and clock at client/proxy |
| **Hostname mismatch** | SAN does not match hostname/SNI | Requested host, SNI, SAN |
| **Unknown CA** | Unknown issuer, unable to get local issuer | Sent chain, trust store, CA rollout |
| **Missing intermediate** | Unable to build/verify chain | Certificate list from server and intermediate bundle |
| **Revoked** | Revocation status reports revoked | OCSP/CRL response and issuer serial |
| **Wrong EKU/Key Usage** | Certificate purpose invalid | `serverAuth`/`clientAuth`, key usage |
| **Wrong private key** | Key mismatch, handshake/signature errors | Public key fingerprints of cert and key pair metadata |
| **Unsupported algorithm** | Handshake failure or algorithm rejected | Signature algorithm, key size, crypto policy |
| **SNI/default certificate** | Client receives cert for another hostname | Listener/virtual host/SNI routing |
| **mTLS client identity rejected** | Client certificate required/unknown | Client chain, EKU, SAN/URI identity, trust bundle |
| **OCSP/CRL failure** | Handshake delays/failures per revocation policy | Stapling, responder reachability, cache age |
| **Certificate not reloaded** | File changed yet process still presents old cert | Secret version, mount behavior, proxy active cert |

Never jump from a terse error string to a single root cause. Different TLS libraries phrase identical faults differently; gather the chain, timestamps, hostname, and trust store as evidence.

## 4. SAN, CN, SNI, and EKU

### 4.1. SAN Is the Identity Modern Clients Check

Subject Alternative Name can hold DNS names, IP addresses, URI identities, or other profile-specific name types. For HTTPS, hostnames match against DNS SANs; when connecting directly to an IP, clients require a matching IP SAN. Do not rely on Common Name (CN) as a universal substitute for SAN.

Example: a certificate with SAN `api.example.com` is not automatically valid for `admin.example.com`. Wildcards have tight matching rules, typically matching only a single label in the permitted position; never assume `*.example.com` matches multi-level subdomains.

### 4.2. SNI Tells the Server Which Certificate to Select

One IP/LB may serve multiple hostnames. Servers/proxies inspect SNI in `ClientHello` to pick the certificate/virtual host. If a client omits SNI, sends the wrong hostname, or listener mappings are wrong, the server may serve its default certificate—producing a hostname mismatch even while the intended virtual host's certificate is completely valid.

### 4.3. EKU and Key Usage

- `serverAuth`: certificate authenticates a TLS server per profile.
- `clientAuth`: certificate authenticates a client in mTLS.
- `digitalSignature`, `keyEncipherment`, and other key usages depend on algorithm/profile.
- A certificate with a valid SAN yet wrong EKU can still be rejected.
- CA policies may enforce specific algorithms, key sizes, policy OIDs, or name constraints.

Never reuse a single leaf certificate arbitrarily across servers, clients, signing, and arbitrary workloads. Follow internal PKI and application profiles.

## 5. Certificate Validity and the Role of Time

### 5.1. `notBefore` and `notAfter`

Every certificate specifies validity start `notBefore` and end `notAfter`. Clients compare these against the clock they use during validation.

- A client clock running **fast** can make a brand-new certificate appear not yet valid.
- A client clock running **slow** can make an expired certificate look valid for extra time.
- A skewed server clock can stamp tokens/signatures/logs with invalid times.
- Two sides skewed in opposite directions produce inconsistent failures across cohorts.

Certificate lifetimes are encoded canonically; tool formatting and UTC displays vary. Compare times using explicit timezones, preferably UTC.

### 5.2. Distinguishing Certificate Faults from Clock Faults

| Observation | Hypotheses | How to Separate |
| --- | --- | --- |
| Several new certs all report not yet valid | Client/proxy clock runs fast, or certs issued with future `notBefore` | Compare UTC from independent source, check `notBefore` across certs |
| Different certs all report expired | Client clock runs slow, or widespread issuer/rotation failure | Compare client, server, proxy clocks and cert chains |
| One hostname fails, another on same LB succeeds | SAN/SNI/listener mapping or specific cert | Inspect cert served for each SNI |
| One node fails, others succeed | Differing trust bundle, clock, or secret reload | Compare node image, NTP offset, bundle version |
| Only one runtime/container fails | Runtime trust store/JVM bundle or clock namespace differs | Compare runtime trust store and time source |
| TLS passes while JWT fails expired/not yet valid | Clock skew or differing token issuer/validator | Compare `iat`, `nbf`, `exp` and UTC on issuer/consumer |
| Errors start after reboot | Time sync/RTC startup or certificate bootstrap | Check boot time, NTP sources, cert validity |

Do not replace certificates before checking clocks, or step clocks before checking certificates; making two concurrent edits ruins attribution.

## 6. Time Synchronization: NTP, `chrony`, PTP, and System Clocks

### 6.1. Wall Clock vs. Monotonic Clock

- **Wall clock / realtime clock:** represents calendar date/time, typically synced to UTC. Used for certificate validity, token timestamps, audit logs, and schedules.
- **Monotonic clock:** advances steadily to measure elapsed durations, timeouts, latency, and in-process deadlines; does not normally jump backward or forward like wall clock adjustments.
- **Hardware RTC:** hardware clock keeping time while powered off; at boot, the OS may seed initial time from it.
- **Virtual clock:** clock exposed by hypervisor/guest kernel; pauses, migrations, or host time faults can introduce skew.

Applications should use monotonic clocks for durations and wall clocks for timestamps. Using wall clocks for timeouts risks negative or wildly long durations during clock adjustments.

### 6.2. NTP

Network Time Protocol synchronizes clocks over networks. NTP clients estimate offset, delay, jitter, and select time sources algorithmically. Key factors:

- Internal vs public NTP sources; which are authoritative for the environment.
- UDP port 123 and network paths to sources.
- Number/diversity, reachability, and quality of sources.
- Offset, frequency drift, root delay/dispersion, and stratum.
- Clock stepping vs slewing per configuration.
- Authentication/NTS if architecture requires it.
- Sync recovery across VM suspend/resume or host live migration.

Standard NTP is not automatically authenticated/encrypted. Network Time Security (NTS) adds authenticated protection where supported and configured.

### 6.3. `chrony` and `ntpd`

`chronyd` is a common Linux time daemon; `chronyc` queries status. Some systems still run `ntpd` and `ntpq`. Never run two daemons controlling the same clock unless specifically supported by OS design; avoid competing clock adjusters.

### 6.4. PTP

Precision Time Protocol (PTP, IEEE 1588) serves environments needing higher precision than NTP on supported networks/hardware, such as telecom, trading, industrial control, and certain instrumentation. PTP requires grandmasters, boundary/transparent clocks, NIC hardware timestamping, and compatible network paths. A service running NTP does not automatically become PTP-synchronized; equally, avoid PTP where app requirements and hardware do not support it.

## 7. Clock Offset, Drift, Jitter, and Stratum

| Term | Meaning | Indicators |
| --- | --- | --- |
| **Offset** | Difference between local clock and reference source | Clock fast/slow by measurable amount |
| **Drift** | Rate at which clock diverges over time | Offset grows if uncorrected |
| **Frequency correction** | Adjusting clock speed to counter drift | Daemon slewing clock frequency |
| **Jitter** | Variance across measurements/delays | Fluctuating offset, unstable source |
| **Delay** | Network path latency to time source | Abnormal RTT/path |
| **Stratum** | Logical hops from reference clock in NTP hierarchy | Higher stratum does not automatically mean wrong clock |
| **Root dispersion/delay** | Accumulated error/delay estimate to reference | Uncertainty bound on time |
| **Leap indicator** | NTP source leap-second status | Unsynchronized source or leap warning |

Never pick sources by low stratum alone; a low-stratum source that is wrong, unstable, or untrusted still causes harm. Assess offset, jitter, dispersion, source diversity, and operational policy.

### 7.1. Step vs. Slew

- **Step:** jumps clock forward/backward immediately by an offset. Can make timestamps discontinuous and disrupt wall-clock-dependent processes.
- **Slew:** gradually adjusts clock speed to converge, avoiding large jumps yet taking longer.
- How daemons handle large offsets depends on configuration and lifecycle phase (e.g., boot vs runtime).
- Never force a production step mid-incident without understanding impacts on databases, consensus, schedulers, logs, and app timers.

### 7.2. No Universal Offset Threshold Fits All Systems

A token system may tolerate skew within a configured leeway; trading/telecom systems have far tighter limits; consensus/leases carry their own timeouts. Runbooks must state **per-protocol/service thresholds**, units, measurement sources, and owners. Never declare "under 1 second skew is safe" for every service.

## 8. Time-Synchronization Failure Modes

### 8.1. NTP Source Unreachable

Causes include blocked UDP/123, DNS failing to resolve sources, route/firewall edits, bad ACLs, broken NTP servers, or unauthorized sources. Clients may hold stale time and drift slowly; some daemons keep the last source listed while reporting unsynchronized.

### 8.2. Wrong or Untrusted Time Source

If a source is misconfigured, compromised, or fed bad upstream time, multiple nodes can skew uniformly in the same direction. Many nodes agreeing on the wrong source does not produce accurate time. Verify source hierarchy and trust rather than merely checking whether machines "agree with each other."

### 8.3. Single Node Skewed Relative to Cluster

A single VM/node may suffer pauses, suspend/resume, host migration, kernel clocksource bugs, or a stopped NTP daemon. Workloads on that node issue bad tokens/logs, making errors appear only on requests routed to that node.

### 8.4. Inconsistent Time Sources

Some nodes use internal NTP, others public pools or hypervisor sync. When sources diverge, clocks can jump between sources after reboots or network changes. Inventory configs and sources by cohort.

### 8.5. Leap Seconds and Leap Smear

Leap seconds and provider time-"smearing" strategies can create temporary divergence if systems mix smeared and unsmeared clocks. Cloud/time providers maintain specific policies; keep sensitive systems on one consistent time standard. Never adjust clocks manually to handle leap events.

### 8.6. RTC/Boot-Time and VM Lifecycle

A wrong RTC can boot machines in the past/future before NTP converges. VM suspend/resume, snapshot restores, or host migrations can introduce offsets. Workloads starting before clock sync completes may fail TLS as not-yet-valid, reject tokens, or break certificate bootstrap.

## 9. Clock-Skew Failures Beyond TLS

| Component | Impact Mechanism | Symptoms |
| --- | --- | --- |
| JWT/OIDC/OAuth | `iat`, `nbf`, `exp` compared across issuer/validator clocks | Tokens not yet valid / expired |
| Kerberos | Ticket lifetimes and timestamp skew | Authentication failures |
| Cloud signed requests | Request signature timestamps | Requests rejected due to clock skew |
| Database | Timestamps, leases, replication/commit ordering | Abnormal logs/replication, transaction timeouts |
| Distributed consensus | Leases, election timeouts, deadlines | Leader churn or expired leases per implementation |
| Queue/job schedulers | Scheduled times, visibility timeouts, retry timestamps | Jobs firing early/late or mis-retrying |
| Audit/security logs | Inconsistent timestamps | Difficult timeline reconstruction and forensics |
| Caches | Time-based expiry/TTLs | Entries expiring early or lingering unexpectedly |
| Certificate validation | `notBefore`/`notAfter` | TLS handshake failures |
| Monitoring | Alert windows/timestamps | False alerts, scrambled event order |
| Backup/restore | Timestamps and retention | Misjudged snapshots/retention |
| Idempotency | Key/window expiration | Duplicates or requests rejected as stale |

Not all distributed systems rely on wall clocks for ordering/consensus; many use logical clocks, monotonic timers, or dedicated protocols. Investigate per implementation rather than blaming NTP for every DB/consensus issue.

## 10. Certificate Lifecycle and Rotation

### 10.1. Basic Lifecycle

1. Inventory endpoints/workloads and owners.
2. Define CA, profile, SANs, EKU, algorithm, and lifetime.
3. Generate private key inside a protected boundary.
4. Submit CSR to CA/issuer.
5. Verify issued certificate identity and chain.
6. Distribute certificate/key via secret manager or approved channel.
7. Reload/restart per app/proxy behavior.
8. Verify the actual served certificate on the wire.
9. Track expiry and auto-renew ahead of deadline.
10. Revoke old certificates when needed, manage trust bundles, and audit.

### 10.2. Overlap During Rotation

Safe rotation normally requires an overlap window so clients/servers trust both old and new certificates during cutover. For CA/root rotation:

- Distribute the new trust anchor before switching leaves.
- Verify client runtimes and workloads received the trust bundle.
- Issue leaves under the new CA/intermediate.
- Roll out by cohort/canary.
- Watch handshakes and mTLS in both directions.
- Remove the old CA only after proving no clients still depend on it.
- Keep a rollback plan covering trust chains and private keys.

Never delete old roots/intermediates immediately when a portal reports distribution complete; clients may carry stale trust stores or older container images.

### 10.3. Renewal Does Not Equal Reload

A certificate manager may update a Kubernetes Secret or file while the process never reloads it. Some proxies watch files; some need a signal/reload; some read certs only at startup. Verify **the certificate presented on the wire** post-renewal, not just resource status.

### 10.4. `cert-manager` in Kubernetes

If the cluster uses `cert-manager`, check resources and conditions within permissions:

~~~bash
kubectl get certificates -A
kubectl describe certificate <certificate-name> -n <namespace>
kubectl get certificaterequests -A
kubectl get issuers,clusterissuers -A
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

Exact resource names and versions depend on installation. Never read/display raw Secret data for routine triage; never print private keys or full certificate secrets into logs/tickets. Inspect metadata/conditions, issuers, renewal times, and public leaf certificates served on endpoints.

### 10.5. `kubeadm` and Control-Plane Certificates

On `kubeadm`-managed clusters, `kubeadm certs check-expiration` helps inventory certain `kubeadm`-managed certificates. It is read-only yet requires control-plane node access and matching version. It does not apply to managed Kubernetes or all custom clusters. Never run `renew` as a diagnostic step; rotation must follow platform runbooks.

## 11. Revocation, OCSP, and CRL

### 11.1. When Is Revocation Needed?

- Private key leaked/compromised.
- Certificate issued with wrong identity or excessive scope.
- Workload/user decommissioned or access revoked.
- CA/issuer detects an issuance flaw.
- Security incident requires invalidating credentials.

Natural expiration differs from revocation. When private key compromise is suspected, prioritize security incident workflows and full rotation/revocation—do not just issue a new leaf and leave the old key active.

### 11.2. OCSP and CRL

- **OCSP:** client queries certificate status by serial/issuer; may use stapling.
- **CRL:** list of revoked certificates published by the CA.
- Client policy dictates behavior when responders are unreachable: hard-fail, soft-fail, or custom rules.
- Stale/missing OCSP stapling can trigger client-specific errors.
- Oversized or stale CRLs can break validation.

Never disable revocation checking broadly to restore TLS without assessing security risk. Check client behavior, responder reachability, caches, and security policies.

## 12. Clocks in Kubernetes and Containers

### 12.1. Node Time vs. Pod Time

Containers normally share the kernel clock with their host node; they do not run independent kernel clocks by default. However, timezones, runtimes/libraries, time namespaces (if used), images, and formatting can vary behavior. One skewed node can break every Pod scheduled on it.

### 12.2. Inspection Scope

- Node host UTC and NTP source/offset.
- Pods/workloads reading time from host kernel and runtimes.
- Control-plane nodes, worker nodes, and external dependencies.
- Container image trust stores and certificate bundles.
- Service mesh sidecar/proxy time, certificate rotation, and tokens.
- Kubelet/API server/client certificate validity.

### 12.3. Safe Checks

~~~bash
# On an authorized Linux node.
date -u
timedatectl status
chronyc tracking
chronyc sources -v

# Inside a container where exec is authorized, read UTC only.
date -u
~~~

If the API server is unreachable, do not rely on `kubectl exec` to inspect Pod time; use approved node agents/host access or independent telemetry. Never "fix" host clock skew by changing a container's timezone.

## 13. Checking Time Synchronization on Linux

### 13.1. Read-Only Commands

~~~bash
# System UTC time and sync status.
date -u
timedatectl status

# If using chrony.
chronyc tracking
chronyc sources -v
chronyc sourcestats -v

# If using ntpd.
ntpq -pn

# Service status depending on distro.
systemctl status chronyd --no-pager
systemctl status ntpd --no-pager

# Hardware RTC if privileges and platform support it.
hwclock --show
~~~

Not every machine has `chrony`/`ntpd` installed or both units present; "command not found" or "inactive" only shows that daemon is unused there. Identify the active daemon from environment standards.

### 13.2. Reading `chrony` Output

- `System time`/offset shows how far the local clock sits from the estimated source.
- `Leap status` indicates synchronized/unsynchronized per `chrony`.
- `Reference ID` and `Stratum` show the selected source.
- `Last offset`, `RMS offset`, `Frequency`, and `Residual freq` track adjustment quality over time.
- `sources -v` displays sources, modes, reachability, polling, and selection status.
- `*` typically indicates the current synced source; `+` indicates combined sources per `chrony` docs. Read according to installed tool version.

A reachable source with bad offset/dispersion is unreliable. Never conclude synchronization solely because the daemon reports `active`.

### 13.3. NTP Path

If NTP sources are unreachable:

- Check DNS resolution if hostnames are configured.
- Verify routes/firewalls/ACLs for UDP 123 per network policy.
- Compare sources across nodes/segments.
- Verify sources are configured properly and authorized.
- Inspect daemon logs and last successful update.
- Determine how long local clocks have been in holdover and estimated drift error.

Never open UDP/123 from all networks to arbitrary sources. Follow the organization's managed NTP hierarchy and allowlists.

## 14. Checking Time on Windows

### 14.1. Query Commands

~~~powershell
# Current UTC time.
[DateTime]::UtcNow.ToString("o")

# Windows Time service status.
Get-Service W32Time

# Sync source and status.
w32tm /query /status
w32tm /query /source
w32tm /query /peers

# Measure offset against an authorized time server.
w32tm /stripchart /computer:<approved-time-server> /samples:5 /dataonly
~~~

`stripchart` sends measurement queries to the specified server; use only approved servers. Do not run resync, switch peers, or edit registry keys during read-only triage.

### 14.2. Domain-Joined Systems

Windows domains rely on domain time hierarchies; never point domain members arbitrarily to public NTP. Kerberos is sensitive to timestamp skew per domain policy. If a domain controller or upstream time source fails, engage AD/Identity SMEs; altering time sources on one isolated host breaks domain hierarchy.

## 15. Endpoint Certificate Inspection Cookbook

### 15.1. Viewing the Certificate Served by an Endpoint

~~~bash
# Connect with exact hostname for SNI and inspect certificate chain.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -showcerts -verify_return_error

# Test an HTTPS request and observe handshake/response.
curl -v --connect-timeout 5 --max-time 10 \
  https://api.example.com/healthz
~~~

Use only authorized hostnames/endpoints. `s_client` output can be long; save only relevant parts and never put tokens/cookies/sensitive headers into tickets. Never pass `-k` or `--insecure` to turn a certificate failure into a passing check.

### 15.2. Inspecting Public Certificate Attributes

If holding an authorized public certificate file:

~~~bash
openssl x509 -in server.crt -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

openssl x509 -in server.crt -noout -ext subjectAltName
openssl x509 -in server.crt -noout -ext extendedKeyUsage
openssl x509 -in server.crt -noout -ext keyUsage
~~~

Public certificates are not private keys. Still avoid posting internal hostnames/serials to public channels against policy.

### 15.3. Checking Chain Offline

~~~bash
# server.crt is leaf, intermediates.pem is intermediate chain,
# ca-bundle.pem is approved trust bundle.
openssl verify -show_chain \
  -CAfile ca-bundle.pem \
  -untrusted intermediates.pem server.crt
~~~

Results apply only to the tested files, bundle, clock, and OpenSSL version in that test environment. They do not prove every production client uses the identical trust store or policy.

### 15.4. Checking mTLS

When mTLS fails, verify separately:

- Which listener/route demands a client certificate?
- Does the client hold a certificate with matching issuer, SAN/URI identity, and `clientAuth` EKU?
- Does the server trust bundle contain the CA that signed the client certificate?
- Can the workload read its private key and does it match the leaf public key?
- Did proxies reload new secrets/certs?
- Does authorization policy accept the authenticated identity post-TLS?
- Are clocks synchronized across client, proxy, issuer, and validator?

Never copy private keys, PKCS#12 passwords, bearer tokens, or secrets into terminal output/tickets. Never run key-export commands "just to inspect" during incidents.

## 16. TLS Termination Across Multiple Hops

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS A"| E["CDN / Edge"]
    E -->|"TLS B"| L["Load Balancer"]
    L -->|"TLS C or mTLS"| G["Ingress / Gateway"]
    G -->|"mTLS D"| P["Service proxy"]
    P -->|"TLS / mTLS E"| A["Application"]
~~~

A system may terminate TLS at the edge and establish new TLS to LB/backends. Certificates, CA trusts, and clocks can differ at every hop. During investigation, build a table:

| Hop | Client Identity | Server Certificate | Trust Store / CA | Clocks to Check |
| --- | --- | --- | --- | --- |
| Client → CDN | Browser/app client | Edge certificate | OS/browser trust | Client + edge |
| CDN → LB | Edge proxy | LB certificate | CDN trust bundle | Edge + LB |
| LB → Ingress | LB identity if mTLS | Ingress certificate | LB trust store | LB + ingress |
| Gateway → service | Gateway workload | Service certificate | Mesh/workload CA | Gateway + service |
| Service → dependency | Service workload | DB/API certificate | Runtime trust bundle | App + dependency |

Checking only the public endpoint misses certificate faults on internal hops. Correlate request IDs and pinpoint the last hop that completed a handshake.

## 17. Distinguishing Certificate Incidents from Clock Incidents

### 17.1. Comparison Matrix

| Signal | Points Toward Certificate/Config | Points Toward Clock/Time |
| --- | --- | --- |
| Only one hostname gets wrong SAN | Likely | Unlikely |
| Multiple distinct certs report not yet valid on one node | Possible issuance issue | Likely node clock running fast |
| Errors only on one runtime image | Trust store/CA bundle | Runtime clock or timezone/library |
| Multiple protocols report expired tokens/tickets | Unlikely cert alone | Clock skew or issuer/validator time |
| Multiple nodes diverge from independent reference | Not explained by certs | NTP source/common time fault |
| Certificate dates valid yet handshake fails | Chain, EKU, SNI, policy | Client clock still needs checking |
| New cert fails on old cohort, old cert still works | Trust rollout/CA chain | Differing clocks or trust bundles |
| Errors start after VM resume | Possible reload/secret issue | Clock jump/time sync prime hypothesis |

### 17.2. Hypothesis-Separating Tests

1. Fetch actual served certificate on the wire using exact SNI.
2. Check `notBefore`/`notAfter`, SAN, issuer, and chain.
3. Read UTC from multiple independent sources.
4. Read time sources/offsets on client, proxy, node, and issuer if authorized.
5. Test the same endpoint from another synchronized vantage point.
6. Compare trust stores and cert bundles between passing and failing cohorts.
7. Check JWT/Kerberos/signed requests if time errors appear concurrently.
8. Change only one factor at a time, recording baselines and outcomes.

## 18. Incident Command for Certificate/Time Incidents

### 18.1. Roles

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Severity, role assignments, update cadence, policy decisions |
| **PKI/Certificate SME** | CAs, chains, profiles, issuance, rotation, revocation |
| **Time/NTP SME** | NTP/chrony/PTP, source hierarchy, offsets, leap policies |
| **Platform/Kubernetes SME** | `cert-manager`, Secret distribution, ingress, mesh, node time |
| **Network/LB SME** | DNS, listeners, TLS termination, UDP/123 paths, routing |
| **Application/Identity SME** | Runtime trust, JWT/OIDC, Kerberos, signed requests, auth |
| **Data/Storage SME** | DB timestamps, replication, leases, transaction correctness |
| **Security approver** | Private-key compromise, revocation, identity, and emergency exceptions |
| **Communications lead** | Sharing verified updates and impact |
| **Scribe** | Timeline, safe serials/fingerprints, sources, offsets, decision log |
| **Provider liaison** | CA/NTP/cloud provider status and support tickets |

### 18.2. Activating Incidents

Base activation on user impact and risk:

- Multiple services cannot establish TLS/mTLS.
- Public APIs, logins, payments, or service-to-service auth fail.
- Clock skew disrupts tokens, Kerberos, signed requests, or databases.
- Certificate/CA faces compromise risk.
- Renewal/rotation breaks with multiple certs nearing expiry.
- Shared time source fails, skewing multiple nodes.
- Monitoring/log timestamps become untrustworthy during another incident.

### 18.3. Splitting Workstreams

- PKI team checks chains/issuers/rotation.
- Time SME measures offsets/sources and per-node spread.
- App/Identity team checks tokens, trust stores, and authorization.
- Network/Platform identifies TLS termination hops and distribution.
- Data team checks transactions, ordering, replication, and audit timelines.

The IC keeps a single unified timeline and avoids teams altering certificates and clocks simultaneously.

## 19. Impact Triage and Severity Matrix

| Condition | Impact / Risk | Handling Direction |
| --- | --- | --- |
| Staging certificate expired | Zero production users | Ticket/renew per policy |
| One internal mTLS service fails with safe fallback | Single workload/cohort impacted | Functional escalation and blast-radius measure |
| Public API cert expired, clients blocked | Wide user-facing outage | Incident Command per policy |
| One node skewed, per-node token errors | Partial auth failures | Platform/Time/Identity coordinate |
| Shared NTP source lost, offsets drifting | No outage yet yet widening risk | Assess holdover, critical services, and backup sources |
| Suspected CA private-key compromise | Broad identity risk | Security incident, authority, and PKI response |
| Clock skew destabilizes database/consensus | Data/availability risk | Data SME, IC, and authority |
| Root rotation breaks trust for old clients | Many clients/runtimes fail connections | Incident by cohort and blast radius |
| Certificate renewal API down yet certs have long lifetime | Recovery/operability risk | Track expiry, prepare approved manual path |

Never assign Sev1 solely by certificate count or seconds of skew. Use the organization's severity matrix, user journeys, security impact, data integrity, and time to expiration.

## 20. Structured Triage Process

### 20.1. Phase A — Impact and Scope

Record:

- Incident ID, severity, timestamp/timezone, and ACK responder.
- Service, hostname, port, TLS termination hop, and client cohorts.
- Public/internal, region/AZ, nodes, runtimes, IPv4/IPv6.
- User journeys, success rate, handshake errors, auth failures, and latency.
- Required certificate serial/fingerprint/issuer/`notBefore`/`notAfter`; never private keys.
- UTC time, NTP source, offset, last sync, and clock uncertainty.
- Recent changes to CAs, certs, trust bundles, NTP sources, OS images, VM lifecycles, or policies.

### 20.2. Phase B — Falsifiable Hypotheses

| Hypothesis | Supporting Evidence | Next Test | Owner |
| --- | --- | --- | --- |
| Leaf certificate expired | `notAfter` passed per multiple trusted clocks | Fetch wire cert by SNI | PKI |
| Client clock runs fast | Multiple new certs show not yet valid on client cohort | Compare UTC and NTP offsets | Time |
| Missing intermediate | Some runtimes fail chain trust | Check server-sent chain and verify offline | PKI |
| Wrong SAN/SNI | Single hostname/listener fails | Compare requested host, SNI, and SAN | Network/PKI |
| Stale trust bundle | Older image cohort fails post-CA rotation | Compare trust bundle versions | Platform |
| NTP source unreachable | Chrony unsynchronized, offset drifting | Check routes/sources/UDP 123 | Time/Network |
| JWT expired/not yet valid | TLS passes while auth fails | Compare `iat`/`nbf`/`exp` and issuer/validator UTC | Identity |
| Cert manager failed to reload | Secret updated yet endpoint serves old cert | Compare Secret version and wire cert | Platform |
| OCSP responder failing | Client policy fails when status unavailable | Check stapling/OCSP behavior | PKI/Network |

### 20.3. Phase C — Selecting Lowest-Risk Checks

Prioritize:

- Reading public certificates on the wire.
- Comparing clocks across multiple sources.
- Inspecting daemon status and sources.
- Comparing trust bundle versions.
- Reading logs/metrics/handshake errors.
- Approved synthetic GETs or mTLS probes.
- Testing on canary/non-production before changing trust/clocks.

Every change needs an owner, approver, operator, blast radius, baseline, stop condition, and rollback.

## 21. Mitigating Certificate Failures

### 21.1. Expired or Expiring Certificates

- Confirm cert matches right endpoint/SNI and chain.
- Check clocks before concluding expiration.
- Follow approved issuance/renewal procedures.
- Verify SAN, EKU, issuer, chain, validity, and key pair.
- Deploy to canary, verify wire certificate and handshake.
- Confirm processes/proxies reloaded the certificate.
- Monitor client cohorts and two-way mTLS.

### 21.2. Chain/Trust Bundle Failures

- Identify leaf, intermediate, root, and trust store per client class.
- Add intermediates in proper order per server profile.
- Distribute new trust anchors before switching leaves to a new CA.
- Check Java/JVM, OS, browser, container image, and embedded runtimes separately.
- Maintain migration overlap per policy.
- Never drop an arbitrary CA into system-wide trust stores just to fix one endpoint.

### 21.3. Wrong SNI/SAN/Listener

- Verify hostname sent by clients and certificate presented by server.
- Fix virtual host/listener mappings under change control.
- Check IPv4/IPv6, CDN/LB/Ingress, and direct backends if present.
- Keep old routes/certs active during transition if design requires.
- Never use `--insecure` or disable verification as customer remediation.

### 21.4. Private Key Compromise

This is a security incident:

- Activate Security/PKI authority.
- Preserve evidence and scope affected keys/serials/identities.
- Revoke certificates per procedure and assess client revocation handling.
- Generate new keys inside protected systems.
- Rotate certificates/secrets in planned dependency order.
- Inspect access logs and signs of unauthorized key usage.
- Never paste keys into chats/tickets or diagnostic scripts.

Issuing a new leaf alone does not resolve the incident if the old private key remains usable or trust policies stay un-updated.

## 22. Mitigating Clock/NTP Failures

### 22.1. Before Making Adjustments

- Confirm UTC using multiple trusted sources and approved time hierarchy.
- Measure offset, dispersion, sources, last sync, and drift trend.
- Scope affected nodes/VMs/containers/regions.
- Identify workloads sensitive to clock jumps: databases, consensus, schedulers, queues, tokens, Kerberos.
- Identify active daemon and current step/slew behavior.
- Evaluate whether the NTP source itself is wrong or compromised.

### 22.2. Restoring Time Sources

- Fix DNS/routes/firewalls to NTP sources per policy.
- Restore NTP services or verified upstream sources.
- Use pre-designed backup sources with proper diversity and trust.
- Verify `chrony`/`ntpd`/Windows Time picks the right source and offset converges.
- Monitor nodes by cohort rather than a single sample machine.
- Check app error rates once clocks stabilize.

### 22.3. Avoid Uncontrolled Manual Clock Changes

Never run `date -s`, `timedatectl set-time`, `chronyc makestep`, `ntpdate`, or edit Windows Time config as ad-hoc production probes. Stepping clocks shifts timestamps backward/forward, impacting leases, tokens, logs, databases, and consensus. If stepping is unavoidable, require Time SME, Data/Platform owners, approvals, batched ordering, monitoring, and rollback/recovery plans.

### 22.4. Handling Leap Smear

If a provider uses leap smear, align dependent components to the same policy. Never mix smeared and unsmeared sources in clusters needing tight clock consistency without explicit design. Document time sources and active policies; never manually adjust clocks to "force UTC" mid-smear.

## 23. Case Study A: Expired Certificate on Ingress

**Hypothetical scenario:** A public API terminates TLS on Ingress/LB. Certificate manager renewed the certificate, yet proxies still present the old expired certificate. Many clients report TLS handshake failures; backend Pods remain healthy.

### 23.1. Illustrative Timeline

| Time ICT | Observations | Interpretation |
| --- | --- | --- |
| **08:00** | Certificate manager reports renewal complete | Control resource updated; does not prove proxy reload |
| **08:05** | External synthetics report certificate expired | Data-facing TLS endpoint still serves old cert |
| **08:08** | Backend health and Pod metrics normal | Failure occurs prior to application |
| **08:12** | `openssl s_client` shows old cert's serial/`notAfter` | Wire-level evidence |
| **08:16** | New Secret version exists; ingress controller logs reload errors | Separates issuance from serving |
| **08:20** | IC assigns PKI/Platform/Network | Verify key pair, chain, and reload mechanics |
| **08:28** | Canary listener loads new cert and handshake passes | Not yet rolled out broadly |
| **08:35** | Certificate deployed in batches; TLS SLIs improve | Mitigated |
| **09:00** | Multi-region/client-class synthetics, mTLS, and transactions pass | Recovered per policy |

Timestamps and services are fictional for training.

### 23.2. Lessons Learned

- Renewal complete in the control plane does not mean the data plane presents the new certificate.
- Inspecting served certificates on the wire by SNI provides decisive evidence.
- Healthy backend Pods do not carry clients past a broken TLS handshake.
- Verify key pairs, chains, reloads, and each ingress/edge cohort.
- Avoid restarting all ingress proxies before understanding reload errors and capacity.

## 24. Case Study B: Clock Skew Rejects New Certificates

**Hypothetical scenario:** A group of VMs resumes after maintenance. Clocks on several VMs run ahead of the reference source. The CA issues leaf certificates with `notBefore` set to current time; clients on those VMs report certificate not yet valid, while some JWTs are rejected by validators.

### 24.1. Timeline

| Time ICT | Observations | Interpretation |
| --- | --- | --- |
| **14:00** | VMs resume post-maintenance | Lifecycle event to correlate |
| **14:04** | Multiple TLS requests fail not yet valid on same cohort | Clock or issuance hypothesis |
| **14:07** | New leaf certs have valid SAN/chain | Does not rule out validity-time issue |
| **14:10** | VM UTC diverges from independent time source | Evidence of clock skew |
| **14:13** | Chrony unsynchronized, NTP source unreachable | Check path to time source |
| **14:18** | Network/Time SME restores NTP path per policy | Monitor offset |
| **14:25** | Offset converges within service limits; TLS and token tests pass | Mitigated/recovered per criteria |
| **14:40** | Remaining node cohorts checked; no abnormal skew left | Scope verified |

### 24.2. Lessons Learned

- A validly issued certificate still fails if client clocks make it appear not yet valid.
- The exact same clock skew breaks JWT/OIDC and sibling systems.
- Never mass-rotate certificates before checking clocks.
- Seeing `chrony` service `active` is insufficient; inspect source, offset, and sync state.

## 25. Case Study C: mTLS Breaks After CA Rotation

**Hypothetical scenario:** Service mesh rotates to a new intermediate CA. Control plane reports new config pushed; some sidecars received the new trust bundle while others run an older image/trust bundle. Old-cohort client workloads fail to trust new server certificates.

### 25.1. Symptoms

- Public HTTPS stays green, yet service-to-service mTLS fails.
- Errors cluster in one namespace or image version.
- Proxies report xDS ACK while upstream handshakes throw unknown CA.
- New leaf certs carry the planned new issuer.
- Trust bundles on failing cohorts lack the needed intermediate/root.

### 25.2. Mitigation

1. Halt further CA/leaf rollout to avoid widening the failing cohort.
2. PKI checks chains and trust transitions.
3. Platform/mesh identifies trust bundle versions per proxy.
4. Distribute overlapping trust bundles via canary.
5. Verify two-way mTLS and identity authorization.
6. Switch leaves completely only once required cohorts trust the new CA.
7. Revoke/retire old CAs per schedule after verifying migration.

Never disable mTLS or fall back to plaintext as a general mitigation. Any emergency exception needs Security authority, narrow scope, and a hard expiration.

## 26. Communicating During Certificate/Time Incidents

### 26.1. Stakeholder Update Template

> **[INC-EXAMPLE-720 | Public API | 08:25 ICT]** Some clients are failing TLS handshakes when calling the API. We verified endpoints are presenting a certificate whose validity fails against client clocks; backend application metrics remain healthy internally. PKI and Platform teams are checking certificate reloading at ingress and verifying clocks across affected nodes. Full client impact scope is not yet confirmed. Next update will follow the Incident Commander's schedule.

### 26.2. Update Template When Suspecting Clock Skew

> **[INC-EXAMPLE-721 | Service mesh | 14:15 ICT]** A group of workloads is experiencing TLS/token authentication errors following VM resumes. Current measurements show clocks on several nodes diverged from reference time sources with NTP clients unsynchronized. Time/Platform teams are restoring time sources per procedure and monitoring offsets; PKI/Identity teams are checking affected certificates and tokens. We will re-verify mTLS and end-to-end transactions before declaring recovery.

### 26.3. Certainty Levels

- **Observed:** serial, issuer, SAN, `notAfter`, and served certificate.
- **Strong evidence:** cohort clocks diverge from independent sources and errors appear only on that cohort.
- **Investigating:** cert manager renewed, checking whether proxies reloaded.
- **Unverified:** revocation behavior across all clients or every endpoint.
- **Recovered within scope:** handshakes and synthetics pass from designated vantage points.

Never put private keys, tokens, full secrets, passwords, or customer data in status updates.

## 27. Sample Runbook for Certificate and Time Incidents

~~~markdown
# Certificate / time synchronization incident — <service/environment>

## 1. Impact
- Incident ID, severity, start time/timezone:
- Service, hostname, port, TLS termination hop:
- Client cohorts, region/AZ, runtime, nodes:
- User journeys, TLS/auth error rate, SLIs:
- IC, PKI owner, Time SME, Platform/App/Data:

## 2. Certificate Evidence
- Leaf serial/fingerprint, subject, issuer:
- SAN, EKU, Key Usage:
- notBefore / notAfter (UTC):
- Chain sent by endpoint, intermediate/root:
- SNI/requested hostname:
- Trust bundle/runtime version:
- OCSP/CRL status/policy:
- Cert manager status, Secret version, reload evidence:
- Private key compromise suspected? (yes/no/unknown)

## 3. Time Evidence
- UTC wall clock by host/node/runtime:
- Time source and hierarchy:
- NTP/chrony/Windows Time status:
- Offset, delay, jitter, dispersion, last sync:
- UDP/123 path and DNS source:
- PTP/grandmaster/leap smear if applicable:
- Monotonic-time-sensitive workloads:

## 4. Hypotheses
| H | Hypothesis | Evidence | Next Test | Owner | Result |
| - | - | - | - | - | - |
| H1 | ... | ... | ... | ... | ... |

## 5. Mitigation
- Chosen action and rationale:
- Approver, one operator, change ID:
- Blast radius/canary/stop conditions:
- Trust overlap, rotation/revocation plan:
- Clock step/slew impact review:
- Rollback/fallback and security guardrails:

## 6. Recovery
- Certificate actually served on the wire:
- TLS and mTLS handshakes across cohorts:
- Token/Kerberos/signed request checks:
- Time offsets/sources across all relevant nodes:
- Business transactions, data, and queues:
- Monitoring/expiry alerts and owners:
- Mitigated/recovered/fully restored:
- Handover ACK and open actions:

## 7. Postmortem
- Timeline and evidence sources:
- PKI/time lifecycle gaps:
- Inventory, renewal, NTP redundancy, and alerting:
- Action owners, due dates, drills, and retests:
~~~

## 28. Pseudo-Policy for Alerts and Guardrails

~~~yaml
# PSEUDO-POLICY — learning illustration, do not deploy directly.
service_id: public-api-production
module: DEVOPS_INCIDENT_MANAGEMENT

certificate_monitoring:
  inventory_all_public_and_internal_endpoints: true
  track_leaf_intermediate_and_root_expiry: true
  probe_certificate_as_served_by_sni: true
  verify_san_eku_chain_and_trust: true
  monitor_renewal_and_reload_separately: true
  monitor_ocsp_crl_when_required: true
  never_export_private_keys_to_logs: true

time_monitoring:
  approved_time_source_hierarchy: true
  track_offset_delay_jitter_dispersion: true
  track_last_successful_sync_and_source: true
  monitor_all_nodes_and_vm_cohorts: true
  record_utc_and_monotonic_duration_separately: true
  document_leap_smear_policy: true

incident_command:
  activate_by_user_impact_security_or_recovery_risk: true
  assign_pki_and_time_specialists: true
  require_security_authority_for_key_compromise: true
  maintain_primary_backup_and_independent_paging: true

safety:
  read_only_evidence_first: true
  no_private_key_or_secret_in_ticket: true
  no_insecure_tls_bypass_as_general_mitigation: true
  no_uncontrolled_clock_step: true
  require_approval_operator_canary_and_rollback: true
  preserve_trust_overlap_during_ca_rotation: true

recovery:
  verify_certificate_on_wire: true
  verify_tls_and_mtls_both_directions: true
  verify_time_offset_against_approved_sources: true
  verify_tokens_identity_and_business_transactions: true
  verify_all_cohorts_and_expiry_alerts: true
~~~

## 29. Certificate and Time Synchronization Drill Matrix

Execute in tabletop, staging, sandboxes, or explicitly approved production change windows. Never intentionally expire public production certs, kill NTP cluster-wide, or swap production root trusts just to test response. Every drill requires blast radius, stop conditions, rollback, and an observer.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **CT01** | Leaf certificate expires on one ingress | Identify wire cert, SNI, and owner |
| **CT02** | New certificate has future `notBefore` | Separate client clock from issuance timing |
| **CT03** | SAN omits new hostname | Identify requested host vs cert mismatch |
| **CT04** | Wrong SNI returns default certificate | Separate listener/SNI mapping from CA trust |
| **CT05** | Server omits intermediate | Inspect served chain and verify against trust bundle |
| **CT06** | Client trust store missing new root | Segment by OS/runtime/image |
| **CT07** | Intermediate CA expired | Identify chain path and CA transition plan |
| **CT08** | Root CA rotated without overlap | Spot client cohorts still untrusting new root |
| **CT09** | mTLS client cert lacks `clientAuth` EKU | Check purpose and identity profile |
| **CT10** | Server trust bundle missing client-signing CA | Check two-way trust and propagation |
| **CT11** | Secret renewed yet proxy presents old cert | Separate issuance, distribution, and reload |
| **CT12** | `cert-manager` fails renewal due to issuer fault | Check Certificate/CertificateRequest/Issuer conditions |
| **CT13** | `kubeadm` control-plane cert nearing expiry | Use right inventory tool/version and owner |
| **CT14** | OCSP responder unreachable | Assess client revocation policy without blindly disabling checks |
| **CT15** | OCSP stapling stale | Check response freshness and edge/proxy config |
| **CT16** | CRL not updated post-revocation | Compare issuer, serial, publication, and client caches |
| **CT17** | Suspected private key leak | Activate Security/PKI, preserve evidence, and rotate |
| **CT18** | NTP UDP/123 blocked by firewall | Trace source/path and restore valid allowlist |
| **CT19** | Chrony service active yet unsynchronized | Inspect sources, offset, leap status, and reachability |
| **CT20** | Shared NTP source serves wrong time | Compare multiple independent sources, inspect hierarchy/trust |
| **CT21** | Single node skewed post-VM resume | Compare host/node cohorts, RTC, and NTP convergence |
| **CT22** | Client clock fast, TLS not-yet-valid | Compare UTC and cert validity window |
| **CT23** | Client clock slow, expired cert accepted | Detect skew and assess security exposure |
| **CT24** | JWT `iat`/`nbf`/`exp` rejected | Compare issuer/validator clocks and token claims |
| **CT25** | Kerberos auth fails from time skew | Engage AD/Identity SME, check domain time hierarchy |
| **CT26** | Cloud signed requests hit clock skew | Check request timestamp and host time |
| **CT27** | Database/consensus leases destabilize on clock step | Protect quorum/writers and engage time SME |
| **CT28** | Inconsistent leap smear across providers | Verify source policy and cohorts |
| **CT29** | Monitoring log timestamps fail correlation | Use UTC, clock offsets, and independent sources |
| **CT30** | Certificate renewal API down while certs remain valid | Calculate expiry runway and prepare approved fallback |
| **CT31** | One AZ carries different trust bundle | Compare images/versions/rollouts and mTLS errors |
| **CT32** | Public TLS works while backend mTLS fails | Identify TLS termination hop and internal CA |
| **CT33** | Certificate manager reports success, listener un-updated | Inspect propagation and certificate on wire |
| **CT34** | NTP source DNS fails to resolve | Separate DNS resolver path from NTP daemon |
| **CT35** | NTP source reachable yet high jitter/dispersion | Evaluate quality, source diversity, and policy |
| **CT36** | Windows domain member uses wrong time source | Run `w32tm` queries, preserve domain hierarchy |
| **CT37** | PTP grandmaster lost, nodes enter holdover | Measure clock quality and precision-sensitive apps |
| **CT38** | Multiple certs expire together due to missing inventory | Find owners, batch-renew, and fix alert coverage |
| **CT39** | Clocks synced yet trust stores remain stale | Separate both hypotheses, check runtime bundles |
| **CT40** | Another Sev1 occurs during prolonged PKI incident | Backup catches alert; IC allocates resources and handover |
| **CT41** | Rotation leaves partial clients on new vs old cert | Measure cohorts, overlap, and reload |
| **CT42** | Valid cert chain rejected by algorithm policy | Check crypto policy and client compatibility |
| **CT43** | App uses wall clock for timeouts, clock steps | Separate realtime from monotonic durations |
| **CT44** | OCSP/CRL hard-fail causes outage when responder fails | Review policy with Security; avoid arbitrary bypasses |
| **CT45** | Postmortem and retest after cert/time incident | Actions have owners, due dates, and retest evidence |

### 29.1. Evidence to Preserve

- Scenario ID, service, environment, scope, and approvals.
- Public certificate metadata: issuer, serial/fingerprint, SAN, EKU, validity.
- Actual served chain by SNI and runtime trust bundle/version.
- UTC time, NTP source, offset, jitter/dispersion, and last sync.
- Per-cohort TLS/mTLS/token/auth results.
- Business transactions, DB/queues, and user SLIs.
- Incident roles, operator, approver, change ID, guardrails, and rollback.
- PASS/FAIL/BLOCKED, open items, owners, and retest dates.

### 29.2. Drill Safety Principles

Never store private keys, sensitive CSRs, tokens, passwords, or secrets in drill records. Never revoke production CAs/certificates, alter root trusts, or step clocks broadly without change approval. If a real incident occurs mid-drill, abort the drill and switch to live incident response.

## 30. Metrics for Evaluating Operational Capability

| Metric | Purpose | Limitations |
| --- | --- | --- |
| **Certificate inventory coverage** | % of endpoints/workloads with owners and expiry tracked | Does not prove certs are served cleanly |
| **Days to expiry / renewal lead time** | Early pre-expiry alerts and remediation runway | Must track leaf/intermediate/root |
| **Certificate served vs desired version** | Catch reload/propagation lag | Needs per-SNI and per-edge probing |
| **TLS/mTLS handshake success** | Measure connection authentication | Does not prove authorization/business success |
| **Chain validation failure by runtime** | Spot broken trust-bundle cohorts | Sampling may miss clients |
| **NTP synchronized coverage** | % of nodes synced to approved sources | Service `active` does not equal synchronized |
| **Clock offset / dispersion** | Measure time quality | Needs workload-specific thresholds |
| **Time source diversity and availability** | Assess holdover/failover resilience | Multiple sources sharing upstream retain common failure |
| **Token/Kerberos auth error rate** | Spot clock/identity impacts | May stem from other policy/credential errors |
| **Time to detect expiry/clock drift** | Measure alert earliness | Alerts must reach ACKed responders |
| **Time to mitigation** | When user impact drops | Differs from verified recovery |
| **Time to verified recovery** | When TLS, auth, time, and business flows pass | Must check multiple cohorts/hops |
| **Rotation success and rollback rate** | Measure lifecycle quality | Consider scope and client diversity |
| **Private-key incident response time** | Measure compromise escalation/rotation | Avoid measuring via live production drills |
| **Drill retest closure** | Post-incident actions verified | Closed ticket alone is not retest proof |

### 30.1. Do Not Merge Recovery States

- **Mitigated:** handshakes/auth or user impact reduced per criteria; some cert/time cohorts may remain pending.
- **Recovered:** valid wire certificates, clocks within service bounds, TLS/mTLS/tokens, and business transactions meet criteria.
- **Fully restored:** inventory/renewal/alerting, trust rollouts, NTP hierarchy, and redundancy returned to design state; cleanup changes have clear owners.

## 31. Blameless Postmortem

### 31.1. Post-Incident Questions

1. Which certificate was actually served on the wire and at which hop?
2. How far did clocks on clients, proxies, nodes, issuers, and validators diverge per independent sources?
3. Did the fault lie in issuance, trust distribution, reload, SNI, validity, or revocation?
4. Why weren't expiry/renewal/clock drift caught earlier?
5. Did inventory cover public/internal endpoints, intermediates, roots, client certs, and secret owners?
6. Did any runtimes/images hold stale trust stores?
7. Did the NTP hierarchy have enough source diversity and offset monitoring?
8. Did VM resume, host migration, reboots, or leap smear contribute?
9. Where did apps use wall clocks instead of monotonic clocks?
10. Were tokens, Kerberos, signed requests, databases, and log timelines affected?
11. Did responders have timely access/approvers and break-glass?
12. Did any action accidentally disable TLS/revocation or broadly step clocks?
13. Do timed-out/auth-failed transactions need retries/reconciliation?
14. Which action items have owners, deadlines, and drill retests?

### 31.2. Sample Action Items

| Finding | Improvement | Pass Evidence |
| --- | --- | --- |
| Tracked expiry only in cert manager | Probe wire certificates by SNI/edge | CT01/33 |
| Secret changed yet proxy missed reload | Alert on desired vs served fingerprint | CT11 |
| Trust bundle lacked overlap during CA rotation | CA migration runbook and cohort tests | CT08/31/41 |
| NTP relied on single source | Time hierarchy with backup/independent sources | CT20/35 |
| Resumed nodes drifted in clock | Verify sync post-boot/resume before critical workloads | CT21 |
| App timeouts used wall clock | Switch to monotonic clocks for durations | CT43 |
| Token failures unlinked from time | Dashboard of issuer/validator offsets and claims | CT24 |
| Private keys lacked response playbook | Security/PKI key-compromise playbook | CT17 |
| Batch of certs expired together | Inventory, owners, expiry alerts, and renewal runway | CT38 |

Postmortems focus on lifecycle design, inventory, time sources, rollouts, observability, and decision authority. Never blame on-call engineers for not immediately distinguishing a certificate fault from clock skew before evidence arrived.

## 32. Synthesis Practice Exercise

### 32.1. Scenario

A production API platform uses ingress TLS, service mesh mTLS, and JWT/OIDC. At **10:15 ICT**, customers report login errors and partial API TLS handshake failures. Hypothetical facts:

- External probes from Region A report leaf certificate expired.
- External probes from Region B receive a certificate with a different serial that is still valid.
- Ingress certificate resource shows renewal completed.
- One group of ingress proxies still presents the old certificate.
- `chrony` on two worker nodes reports unsynchronized; their clocks run slow compared to independent sources.
- Some TLS calls to public endpoints fail in Region A; some service-to-service JWTs report expired.
- Database commit metrics look normal, yet retry queues are climbing.
- A recent CA rotation added a new intermediate; an older image may lack that intermediate.
- Kubernetes control plane is reachable; several proxies have not picked up/reloaded new configs.

This is a fictional scenario for training.

### 32.2. Questions

1. Can you conclude a single root cause of expired certificate?
2. Why are the two regions receiving different serials?
3. Does renewal complete on the Kubernetes resource prove ingress serves the new cert?
4. How can a slow clock alter how certificates are evaluated?
5. Which direction does clock skew break JWT `exp` depending on issuer vs validator?
6. Which runtimes/images must be checked for the new intermediate?
7. Should all ingress proxies be restarted simultaneously?
8. How should workstreams be divided across PKI, Time, Platform, Identity, App, and Data?
9. Does the rising retry queue require the Data SME to check idempotency?
10. Which mitigation carries the lowest blast radius?
11. Which criteria confirm TLS and mTLS recovery?
12. Why can't the incident be closed as soon as public TLS turns healthy?
13. Write a status update without guessing a single root cause.
14. Name four drills to add after the incident.

### 32.3. Suggested Solution Guide

**1.** No. At least three hypotheses coexist: proxies failed to reload certs, worker clock skew, and trust bundles missing an intermediate. Prove the scope of each fault.

**2.** Likely unsynced edge/ingress certificate cohorts, regional load balancing, or propagation lag. Compare SNI, endpoints, proxy instances, serials/fingerprints, and timestamps.

**3.** No. Resource renewal proves only the control-plane object updated as reported; inspect certificates on the wire at each proxy/edge.

**4.** A slow clock makes an already-expired certificate appear valid longer under that wrong clock. A fast clock makes a new certificate appear before `notBefore`. Compare clocks against independent sources.

**5.** If the validator clock runs fast, tokens expire prematurely; if slow, expired tokens stay accepted longer or newly issued tokens look not yet valid depending on claims and implementation. Compare issuer/validator clocks and claims.

**6.** Compare trust bundles/runtimes across older images, JVM/OS containers, sidecars, and gateways; check server-sent chains and trusted CAs.

**7.** No. Check capacity, active configs, cert reload behavior, and canaries first; broad restarts can cause a new outage.

**8.** PKI checks chains/issuance; Time checks sources/offsets; Platform checks Secrets/proxy reloads; Identity checks JWT issuers/validators; App checks journeys/retries; Data checks queues/commits/idempotency; IC coordinates.

**9.** Yes. Timeouts/auth failures trigger retries; check whether transactions committed, idempotency keys, and backlog before replaying.

**10.** Remediate by cohort: verify certs/clocks/trust first, canary reloads or restore time sources with approval; avoid altering CAs, clocks, and proxies simultaneously unless required.

**11.** Public handshakes by SNI/region, two-way mTLS, chains/EKU/trust, proxy active fingerprints, and token/auth tests all pass.

**12.** JWTs, internal mTLS, queues/backlog, node clocks, and certificates on internal hops still require verification.

**13.** Example: "A subset of clients is experiencing TLS/authentication failures. We verified different certificates are presented across two regions; one ingress group has not picked up the new certificate. Concurrently, several workers are out of time sync and under inspection by Time/Platform teams. PKI and Identity teams are checking trust chains/tokens; Data is monitoring retry queues and transactions. No single root cause is concluded yet."

**14.** Pick CT08, CT11, CT21, CT24, CT31, CT33, CT35, CT41 or equivalent, with evidence and retests.

### 32.4. Passing Criteria

- Separates certificate issuance, distribution, reload, and actual wire certificate.
- Measures clock offsets from independent sources and understands `notBefore`/`notAfter` effects.
- Distinguishes SAN/SNI/chains/trust/EKU/revocation and TLS termination hops.
- Verifies JWT/mTLS/business transactions, not merely public handshakes.
- Mitigates by cohort, canary, authority, and rollback while protecting private keys.
- Maintains IC, owners, data checks, clear status updates, and handovers.

## 33. On-Call Operations Checklist

### Scope and Impact

- [ ] Incident ID, severity, timestamp/timezone, primary ACK, and IC (when needed) recorded.
- [ ] Service, hostname, SNI, TLS termination hop, region/AZ, runtime, and cohorts documented.
- [ ] User SLIs, handshake/auth errors, transactions, and queues/backlog measured.
- [ ] Public TLS, internal mTLS, JWT/OIDC, Kerberos, and signed requests separated.
- [ ] Independent observation sources identified; missing telemetry logged as unknown.

### Certificate/PKI

- [ ] Live wire certificate fetched using exact SNI.
- [ ] Serial/fingerprint, issuer, SAN, EKU, Key Usage, and validity inspected.
- [ ] Chains, intermediates, roots, and runtime trust bundles compared.
- [ ] OCSP/CRL/stapling checked per policy.
- [ ] Renewal, distribution, reload, and active certificates inspected separately.
- [ ] Private keys never appear in logs, tickets, chats, or outputs.
- [ ] If compromise suspected, Security/PKI authority and revocation plans activated.

### Time Synchronization

- [ ] UTC from independent sources compared against clients, proxies, nodes, issuers, and validators.
- [ ] NTP/chrony/Windows Time/PTP sources and sync states checked.
- [ ] Offset, jitter, dispersion, last sync, and drift trend recorded.
- [ ] DNS/routes/firewalls to time sources and UDP/123 verified per policy.
- [ ] RTC, VM resume/migration, leap smear, and source hierarchy inspected if relevant.
- [ ] Wall clocks and monotonic clocks never confused.
- [ ] Production clocks never stepped without approval and impact review.

### Coordination, Mitigation, and Recovery

- [ ] PKI, Time, Platform, Network, Identity, App, Data, and Security owners assigned.
- [ ] Each change has approver, one operator, scope, canary, stop conditions, and rollback.
- [ ] Never use `--insecure`, disable mTLS/revocation, or add arbitrary CAs as a blanket fix.
- [ ] Never mass-restart proxies/nodes before checking capacity and active configs.
- [ ] TLS/mTLS, tokens, auth, business transactions, queues, and data correctness pass criteria.
- [ ] Clock offsets/sources across all cohorts fall within service tolerances.
- [ ] Wire certificates, trust bundles, renewal alerts, and expiry inventories verified.
- [ ] Mitigated/recovered/fully restored separated clearly.
- [ ] Handover includes read-back/ACK, owners, and deadlines for open items.
- [ ] Blameless postmortem includes drill retests and passing evidence.

## Summary

Certificate and time-synchronization incidents frequently present identical symptoms yet demand distinct investigations. Certificates can fail due to expiration, not-yet-valid dates, wrong SAN/SNI, missing intermediates, stale trust bundles, mismatched EKUs, revocation, or un-reloaded proxies. Clocks can fail due to unreachable/wrong NTP sources, drift, VM lifecycles, leap smear, or mixed sources—rippling across TLS, JWT/OIDC, Kerberos, signed requests, databases, queues, and log correlation.

A reliable response process is **measure user impact → capture live wire certificate → check chain/identity/validity/trust → measure UTC and offsets from independent time sources → inspect each TLS termination hop and runtime cohort → Incident Command chooses canary/approved/rollback-ready mitigations → verify TLS, mTLS, tokens, transactions, data, and clocks → handover, postmortem, and drills**. Never expose private keys in shared tools, bypass TLS verification, or step clocks arbitrarily; every edit needs evidence, scope, and accountability.
