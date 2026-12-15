# Limiting Workload Uploads: Egress Controls and Data Loss Prevention

## 1. Why Are Workload Uploads a Critical Security Boundary?

A workload on Kubernetes, a virtual machine, a serverless platform, or a CI/CD system may send data outward to complete legitimate tasks: pushing artifacts to a repository, syncing backups, sending telemetry, updating partner data, or writing processing results to object storage. Yet that same **upload** capability can be abused: sending customer information to an unauthorized cloud account, leaking secrets via HTTP requests, sending a database dump to a file-sharing service, or transferring data to a destination outside the approved scope.

**Limiting workload uploads** is not merely setting a **file size cap**. It is a set of policies defining:

1. **Which workloads** are permitted to send data outward?
2. **Which data types** may cross the trust boundary?
3. **Which destinations** may receive data, and who owns those destinations?
4. **Which protocols, transport paths, and operations** are allowed?
5. **What upload volume, rate, and frequency** stay within business bounds?
6. **Who approves exceptions**, what gets logged, how is it monitored, and can transfers be blocked or revoked upon anomaly?

Within the **SECURITY_NETWORK_SECURITY** module, this topic connects **network segmentation, firewalls, IDS/IPS, proxies, TLS/mTLS, DNS, Zero Trust Network Access, cloud network security, flow log analysis, threat modeling, and data loss prevention (DLP)**. Network layers narrow data exit paths, while **identity and application/data-layer policy** determine whether an upload is allowed.

### 1.1. Learning Objectives

After this lesson, learners can:

- Distinguish **egress allowlists, network byte quotas, L7 upload policies, DLP content inspection, object-level IAM**, and business limits.
- Model **workload identity → destination → data → upload action** instead of relying solely on source IP.
- Explain why **HTTPS/TLS, proxies, NAT, DNS, multipart uploads, signed URLs, gRPC streams, and QUIC** complicate upload enforcement.
- Design **network default deny, egress gateways, proxy authorization, DLP, object storage policies, audits, and rate/volume controls** aligned with real boundaries.
- Distinguish what is **visible** in VPC flow logs, firewalls, L7 proxies, applications, and data stores; avoid concluding exfiltration purely from byte counts.
- Complete an **offline Python lab** classifying simulated uploads, building an **ALLOW/DENY** test matrix, runbook, and safe operations.

### 1.2. Essentials to Remember Up Front

**Blocking all HTTP POSTs** is not a complete DLP policy: uploads can use **PUT, PATCH, gRPC client streams, WebSockets, S3 multipart, chunked requests, or other protocols**. Conversely, a POST might be a small valid JSON call rather than a file upload.

**HTTPS does not prevent data leakage by itself.** TLS protects confidentiality in transit to an authenticated peer, but if a workload is permitted to connect and transmit content to a destination that should not receive that data, TLS delivers it cleanly.

**NetworkPolicy sees only network paths per CNI capabilities** and cannot tell whether a request carries **bank account numbers, customer records, or proprietary source code**. Inspecting content requires a point authorized to see plaintext or trustworthy metadata in the application/data plane.

## 2. How Does a Legitimate Upload Differ from Data Loss?

Not every egress upload should be labeled **data exfiltration**. What matters is **data source, purpose, permissions, recipient, content type, and context**.

| Activity | Potentially Legitimate When | Risk |
|---|---|---|
| CI runner pushes artifacts to registry | Organization-owned registry, approved image, role scoped to target repo | Pushing source/sensitive build artifacts to a personal registry |
| Backup job uploads snapshot to object storage | Approved bucket/account/region, proper encryption/retention | Backup containing PII written to a public bucket or foreign account |
| App sends logs/telemetry | Fields scrubbed of secrets/PII, approved destination | Uploading raw Authorization tokens, request bodies, database queries |
| Service sends partner reports | Valid contract, data classification, recipient identity, active approval | Sending data beyond contract scope or to wrong tenant |
| ML workload sends training results | Approved dataset, free of unauthorized sensitive records | Exporting full training corpus instead of metrics |
| Security agent sends investigation samples | Incident approval, legal/privacy review, and protected channel | Sending dumps containing credentials/PII outside controlled storage |

A workload may send data **to the right domain yet the wrong object/bucket/account**. For example, the destination is the object-storage API of the same cloud provider: an **official hostname** does not guarantee the **bucket belongs to the company**. Therefore combine **destination ownership, IAM resource policies, tenant/account IDs, and application-level authorization**, rather than allowlisting generic storage domains alone.

### 2.1. Four Data Categories

| Data Category | Examples | Control Direction |
|---|---|---|
| **Public** | Published docs, approved open-source code | Allow per purpose and rate quota |
| **Internal** | Scrubbed logs, secret-free configurations | Send only to approved services with audit |
| **Confidential** | Customer data, corporate reports, private source | Destination/recipient allowlist, content policy, approval |
| **Restricted** | Private keys, access tokens, regulated data, sensitive dumps | Default deny outside tightly approved and monitored workflows |

These tiers are **modeling examples**, not a substitute for an organization's real taxonomy. Account for **data owners, legal/privacy obligations, residency, and business need**. Also never trust self-asserted metadata like an **X-Data-Class: Public** header if a compromised workload can forge labels.

### 2.2. Egress Control vs. DLP

- **Egress control:** Controls where a workload can connect, by protocol/port/destination/identity and sometimes quotas.
- **DLP:** Detects or stops sensitive data from leaving unauthorized boundaries based on **content, labels, fingerprints, or context**, depending on enforcement point.
- **Application authorization:** Authorizes whether a workload may perform an **upload action, to which repository/bucket, and with which tenant's data**.
- **Quota/rate limiting:** Caps **usage volume**, without proving content legitimacy.
- **Auditing/detection:** Tracks and investigates outbound activity; may lag or lack full evidence.

**No single layer covers everything.** A firewall ALLOW on TCP/443 does not prove the payload is authorized. DLP reporting "no card numbers" does not prove the upload belongs to the right tenant. A 100 MiB/day quota still permits leaking a 1 KiB secret.

## 3. Threat Model and Potential Upload Paths

~~~mermaid
flowchart LR
    A["App / Worker / Pod"] --> C["CNI, SG, cloud route"]
    C --> G["Egress proxy / service mesh gateway"]
    G --> F["Firewall / NAT / DNS policy"]
    F --> D["Approved partner / object storage"]
    C -. "Potential direct route" .-> U["Unapproved endpoint"]
    A --> L["Application logs / traces"]
    L --> T["Telemetry sink"]
    A --> M["Metadata or cloud identity service"]
    M -. "Scoped temporary credentials" .-> A
    G -. "Decision logs" .-> S["SIEM / DLP / data governance"]
    D -. "Object/action audit" .-> S
~~~

### 3.1. Surfaces Attackers or Misconfigurations Can Exploit

| Surface | Scenario | Consequence |
|---|---|---|
| **App RCE/SSRF** | Controlled process sends requests to attacker-chosen targets | Exfiltration over existing egress paths |
| **Over-privileged cloud workload identity** | Pod can write any bucket/account or mint broad pre-signed URLs | Data transfer to out-of-scope resources |
| **Egress ANY/ANY** | Pod allowed TCP/443 to any IP/host | Proxy bypass, uploads via unknown services |
| **Shared CDN/cloud hostname** | Domain allowlist shared across many tenants | Sending to attacker-owned bucket or SaaS workspace |
| **DNS/IPv6/alternate protocol** | Policy covers only IPv4/TCP or trusts self-declared hostnames | Upload path skips intended PEP |
| **Logs and error telemetry** | App accidentally logs bodies/tokens to a third party | Data leak over a "legitimate" channel |
| **Multi-part/chunking** | Many small chunks bypass per-request checks | Cumulative sensitive data exported |
| **Pre-upload compression/encryption** | DLP gateway sees only ciphertext or unsupported archives | Content inspection turns blind |
| **Signed URLs** | URL authorizes writing to an external bucket | Signature-valid operation violating business policy |
| **NAT/shared IP** | Multiple Pods share one public egress IP | Misattribution of exfiltrating workload |
| **Proxy misconfiguration** | Port bypass, CONNECT tunneling, wildcard domains | Egress policy unenforced |
| **Supply-chain/agent** | SDK or telemetry library transmits more data than contracted | Exposure via network-approved dependency |

### 3.2. Trust Boundaries

1. **Data boundary:** public/internal/confidential/restricted data tiers.
2. **Workload boundary:** Pod/VM/function identity, namespace, cluster, account, and Prod/Dev environments.
3. **Network boundary:** VPC/VNet, CNI, egress gateway, service-to-service tunnels, public Internet.
4. **Tenant/ownership boundary:** receiving object storage bucket, SaaS workspace, cloud account/project.
5. **Policy boundary:** who can edit allowlists, DLP rules, quotas, proxies, and exceptions?
6. **Observability boundary:** who can view payloads/logs, reports, DLP matches, or quarantined data?

**Sensitive assets require multiple independent controls.** A path from a Prod Pod to cloud-managed object storage can still cross an **ownership/trust boundary** if credentials and bucket policies permit writing to an external account.

## 4. Unit of Decision: Workload, Data, Destination, and Action

A useful policy should express:

\[
\text{PermitUpload} =
\text{AuthenticatedWorkload}
\land \text{AuthorizedAction}
\land \text{ApprovedDestination}
\land \text{PermittedData}
\land \text{ContextWithinLimits}
\]

**This expression is a conceptual model**, not rule syntax or an exhaustive check for every backend. Each component must have **a trusted data source, an enforcement point, and evidence**.

| Evaluation Dimension | Example | Required Data |
|---|---|---|
| **Workload** | Namespace `prod-analytics`, ServiceAccount `report-writer`, signed image | K8s/workload identity, IAM principal, deployment owner |
| **Recipient** | Bucket `report-exports` in company cloud account | Account/bucket ID, approved tenant/repository, network endpoint |
| **Operation** | `PutObject` under prefix `reports/daily/`, no `DeleteObject` | IAM/object policy, API method/resource |
| **Data** | De-identified report, `Internal` label | Data governance, DLP classification, file provenance |
| **Volume** | Max 50 MiB/upload; hourly/daily budget | Layer with accurate request bytes and quota accounting |
| **Time/context** | Approved batch window; not off-schedule | Job identity, change ticket, UTC, entitlement/JIT |
| **Transport** | TLS verified for exact hostname; approved region | HTTPS/mTLS, egress proxy, provider endpoint |
| **Failure action** | DENY, step-up, quarantine, or alert-only per policy | Policy owner, enforcement capabilities |

### 4.1. One Identity Must Not Represent Every Workload

**A static API key shared across 20 Pods** complicates attribution and revocation. On Kubernetes, use **ServiceAccount identities**, cloud workload federation, or mTLS SPIFFE identities combined with **short-lived cloud credentials**. Yet a **valid ServiceAccount is not enough** if the IAM role spans other buckets or an attacker hijacks the compromised process's identity.

### 4.2. Never Treat "Source IP" as Absolute Upload Authority

NAT gateways aggregate multiple workloads behind one public IP; Pod IPs are recycled; load balancers/proxies rewrite source IPs. Prefer **cryptographically verified workload identities** paired with resource authorization. IP/port/subnet rules are only an **additional network defense layer**.

### 4.3. Identify Destinations at the Appropriate Layer

**TCP destination IP/port** reveals neither the target bucket, account, nor tenant; **TLS SNI** does not always match HTTP Host and may be hidden by ECH depending on deployment; **HTTP Host/path** is only visible at an L7 termination point. For managed object stores, **storage API/authorization** or an application broker distinguishes **bucket/key/role** far more reliably than allowlisting cloud provider FQDNs alone.

## 5. Control Layer Map: From Pod to Data Store

~~~mermaid
flowchart LR
    W["Workload identity / app"] --> N["CNI NetworkPolicy / SG"]
    N --> P["Outbound L7 proxy / egress gateway"]
    P --> F["NAT / DNS resolver / cloud firewall"]
    F --> R["Remote API or object store"]
    I["IAM / resource policy"] -. "Authenticated authorization" .-> R
    D["DLP / classification"] -. "Inspect when plaintext available" .-> P
    D -. "Pre-upload scan / labels" .-> W
    O["Observability"] -. "Metrics / decisions" .-> W
    P -. "L7 logs" .-> O
    F -. "Network flows" .-> O
    R -. "Object audit" .-> O
~~~

| Control Point | What It Excels At | What It Cannot Do Alone |
|---|---|---|
| **Kubernetes NetworkPolicy/CNI** | Pod/namespace ingress/egress by IP/port/pod selectors if CNI supports | Read file contents, decide bucket/object, native FQDN rules |
| **Cloud SG/NACL/firewall** | Network segments, routes, transport/protocol, some identity/app rules per product | Prove every upload matches allowed data class without L7 inspection |
| **DNS filtering** | Block resolution of forbidden domains along managed DNS paths | Stop direct-IP/DoH/alternate resolvers/tunnels without other enforcement |
| **L7 outbound proxy** | HTTP method/Host/path, byte streaming, per-request policy when seeing plaintext | Inspect app TLS passthrough ciphertext or unsupported protocols |
| **DLP scanner** | Pre-upload or in-gateway content classification within capabilities | Guarantee zero sensitive data inside compressed/encrypted/unrecognized formats |
| **Application upload broker** | Data owner, tenant, object type, destination account, approval workflows | Block direct network bypass if Pods still hold raw egress |
| **Cloud IAM/resource policy** | `PutObject`/role/bucket/account/region/prefix per provider support | Detect sensitive content purely from IAM actions |
| **Storage service audit** | Object owner, operation, identity, bytes, timestamp per logs | Prove blocked pre-store uploads or other app side effects |
| **SIEM/flow logs** | Detect volume/destination anomalies and correlate context | Block in real time by itself or inspect payloads when metadata-only |

### 5.1. Defense-in-Depth Does Not Mean Infinite Proxies

Every extra hop adds **latency, cost, blast radius, and temporary data storage**. Pick points where **policy can be enforced most accurately**: IAM/object policies for resource access, app-side classification before encryption, firewalls/CNIs against bypass, proxies for HTTP metadata, and DLP where inspection is authorized.

### 5.2. Distinguishing Types of ALLOW

An **ALLOW** in NetworkPolicy only states the packet path was permitted at one point. An **ALLOW** at a proxy might cover only Host and POST. An **ALLOW** at an object store proves the identity has permission to **PutObject into a bucket**. Calling an upload business-compliant requires verifying **the right data, right recipient/account, right scope, and approval**. Never extrapolate one ALLOW to all layers.

## 6. Kubernetes Egress: NetworkPolicy and the CNI Layer

A Pod may only need **DNS, an identity broker, internal services, and an approved object-storage gateway**, with zero direct Internet egress. Namespace/workload **default-deny egress** narrows exit paths, yet works only when the **CNI enforces NetworkPolicy** and rules match real data paths.

### 6.1. Namespace Default-Deny Example

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: prod-reports
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

This policy **isolates egress for selected Pods** according to the implemented NetworkPolicy behavior; it **does not turn off all egress across the cluster**. CNI implementations vary; service meshes, hostNetwork traffic, NodeLocal DNSCache, cloud-managed services, and out-of-scope protocols must be tested separately.

### 6.2. Opening Only DNS and the Upload Broker

Illustrative example permitting only Pods labeled **app=report-writer** to reach TCP/443 on Pod **upload-broker** in namespace **platform-security**, plus DNS to **kube-dns** Pods in **kube-system**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: report-writer-approved-egress
  namespace: prod-reports
spec:
  podSelector:
    matchLabels:
      app: report-writer
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-security
          podSelector:
            matchLabels:
              app: upload-broker
      ports:
        - protocol: TCP
          port: 443
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Labels, ports, and topology are illustrative assumptions.** In live clusters, DNS may run via **NodeLocal DNSCache/hostNetwork**, the upload broker as a Service VIP via kube-proxy/eBPF, or different ports due to sidecar interception. Verify the **actual packet destination at the enforcement point** and pair with ingress policy on the broker. Allowing DNS also does not stop browsers/workloads from using **DoH over an open TCP/443 path** if an alternate resolver is reachable.

### 6.3. Do Not Equate CIDR Rules with FQDN Policies

Standard Kubernetes NetworkPolicy supports **IP blocks, selectors, and ports**, without standard FQDN rules. Some CNIs provide **extended FQDN egress policies** or egress gateways, requiring care around **DNS caching, TTLs, CDN/shared IPs, IPv6, and direct-IP bypass**. When destinations are **cloud object stores with dynamic/shared IPs**, prefer **private endpoints, resource policies, upload brokers, or egress gateways** instead of opening broad public CIDRs.

### 6.4. Scope Not Covered Automatically

- Pods using **hostNetwork**, node agents/processes, and privileged workloads may hit different mechanisms.
- **Service mesh sidecars** may originate traffic from the same Pod network namespace to different ports/interception paths.
- **IPv6 and dual-stack** must be tested equivalently to IPv4.
- Never assume **both DNS queries and TCP connections** pass through one rule set merely because a NetworkPolicy exists.
- Egress policies do not enforce **data classification, per-object permissions, quotas, or API method limits**.

### 6.5. Verifying ALLOW/DENY After Changes

In authorized lab/staging environments, confirm:

1. `report-writer` calling `upload-broker` on TCP/443 gets **ALLOW**, and DNS works.
2. `report-writer` calling an **arbitrary external endpoint** gets **DENY**.
3. Other workloads in the namespace cannot **impersonate `report-writer` solely by forging Pod labels** lacking admission/RBAC guards.
4. The broker accepts only **authenticated workload identities**, never trusting an allowed TCP connection by itself.
5. **Direct Pod IPs, Service VIPs, IPv4/IPv6, DR regions, and node bypasses** introduce no out-of-policy paths.

## 7. Egress Proxies and Gateways: Governing HTTP Uploads

An outbound HTTP proxy can inspect requests before they reach external services. Placed at the **right point** with access to HTTP payloads/metadata, it enforces policy by **method, destination, URL path, request content type, identity, byte quota, and DLP rules**.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload: report-writer
    participant P as Egress proxy / upload broker
    participant D as DLP/policy decision
    participant S as Approved storage API
    W->>P: Authorized upload request
    P->>D: Identity, recipient account, labels, declared size, policy
    D-->>P: ALLOW with limit and content obligations
    P->>P: Stream count, inspect if allowed, enforce limits
    P->>S: TLS validated and authorized write
    S-->>P: Storage response / object ID
    P-->>W: Result, sanitized error
    P-->>D: Decision metadata / completion
~~~

**Some architectures use a dedicated upload broker instead of a generic forward proxy.** A broker verifies bucket, tenant, object namespace, and data owner prior to issuing or executing uploads; a generic CONNECT proxy only sees a tunnel and cannot natively know HTTP paths or recipient accounts inside TLS.

### 7.1. Three Distinct Proxy Mechanisms

| Mechanism | What the Proxy Sees | Limitations |
|---|---|---|
| **Plaintext HTTP forward proxy** | Method/Host/path/headers/body on the plaintext leg | Viable only if workload-to-proxy link protection matches risk |
| **HTTP CONNECT TCP tunnel** | CONNECT target and tunnel socket metadata; HTTPS content stays encrypted | Blind to URLs, HTTP PUT/POST bodies, or object keys inside |
| **Organization-controlled TLS termination/inspection** | L7 content and request metadata post-decryption | Requires trust management, key/PII protection, legal policy; incompatible with E2E/pinning |

**Do not enable blanket TLS decryption everywhere just to inspect uploads.** For highly sensitive data, **app-side inspection prior to encryption**, metadata-only proxies, or **resource-side object permissions** may fit better. Use TLS inspection only with organizational authority, clear purpose, narrow scope, and strict proxy secret hygiene.

### 7.2. Example Outbound HTTP Policy Intent

~~~yaml
# Illustrative PSEUDOCODE, NOT valid vendor configuration.
policy_id: prod-report-upload-v1
source_workload:
  namespace: prod-reports
  service_account: report-writer
destination:
  owner_account: company-production
  service: approved-upload-broker
  bucket: compliance-reports
  object_prefix: reports/daily/
operations:
  allowed: [PUT]
  max_single_upload_bytes: 52428800
data:
  allowed_classifications: [Internal]
  require_preupload_scan: true
transport:
  tls_peer_verified: true
  default_unknown_destination: DENY
accounting:
  max_uploaded_bytes_per_hour: 209715200
  max_concurrent_uploads: 2
on_dlp_unavailable: DENY
audit:
  log_decision_and_bytes_without_payload: true
~~~

**Numbers like 50 MiB/request, 200 MiB/hour, and 2 concurrent uploads are examples**, not universal limits. Valid uploads can be far larger (backups, ML artifacts), while a sub-1 KiB secret leak is still a breach. Quotas **cap impact**, without proving payloads are safe.

### 7.3. Beware HTTP Semantics

Uploads can arrive via:

- Direct object **PUT**, form **POST**, partial update **PATCH**.
- **HTTP chunked transfer** omitting `Content-Length`.
- HTTP/2 **DATA frames** across multiplexed streams.
- **Content-Encoding gzip**, ZIP archives, or pre-encrypted blobs.
- **multipart/form-data** or **S3-style multipart uploads** spanning multiple requests.
- **gRPC client/bidirectional streams**, WebSocket binary frames.
- API-specific batch operations embedding records in a **JSON body** with no filename.

Never check **`Content-Length`** alone and assume it reflects actual transmitted bytes. Where headers are missing, forged, or streamed indefinitely, enforce **streaming byte counters, aggregate budgets, timeouts, max body/part limits, and early-abort behavior** per implementation.

## 8. Controlling Upload Destinations: Host, Cloud Account, Bucket, and Object

When a workload can call an **object-storage.example provider API**, the harder question is **can it write to every bucket on that provider?** Network addresses, hostnames, and bucket owners are three different concepts.

### 8.1. Distinguishing Five Destination Identifiers

| Destination Attribute | Example | Assurance Level |
|---|---|---|
| **Destination IP** | `198.51.100.15` | Shared network address, shifts across CDNs/NAT |
| **DNS hostname** | `uploads.storage.example.org` | Can be shared across tenants; resolution-dependent |
| **TLS peer identity** | Valid certificate for hostname | Authenticates the server, not the bucket owner |
| **Cloud account / tenant ID** | `company-production` | Identifies resource custodian; needs IAM/broker verification |
| **Bucket/object/container/key** | `reports/daily/2026-11-28.json` | Exact resource; enforces permissions/labels/region |

The **`198.51.100.0/24`** block is a documentation TEST-NET range, not a real production target IP.

### 8.2. Cloud IAM/Resource Policy

Effective object storage protection normally requires:

1. **Dedicated workload identity/role** holding only required write APIs.
2. **Specific bucket/container and object key prefix** permissions per provider support.
3. **Resource/account/tenant owner constraints**, preventing writes to arbitrary buckets under the same hostname.
4. Blocking **public grants, insecure transport, unencrypted objects, or cross-region transfers** per policy and service support.
5. **Storage service audit logs** for object create/complete events, requester identity, bucket/key, timestamp, and status.
6. Governing **who can modify IAM/resource policies** or issue delegations/signed URLs.

Never conflate IAM syntax across AWS S3, Azure Blob, and Google Cloud Storage. Action names, resource scopes, conditions, identity federation, and object logging **differ across providers and services**.

### 8.3. Comparing Three Storage Egress Patterns

| Design | Strengths | Risks to Mitigate |
|---|---|---|
| Workload uploads directly with narrow cloud role | High performance, native cloud API support | Role must constrain bucket/account; pre-upload content scan needed |
| Workload via approved upload broker | Broker enforces business recipient/object/data labels | Broker becomes sensitive chokepoint; needs scaling and isolation |
| Workload via egress TLS inspection proxy | Centralized L7 filtering where supported | TLS compatibility, privacy, secrets at proxy, bypass control |

### 8.4. Private Endpoints Do Not Guarantee Organization Ownership

Private connectivity like cloud private endpoints keeps traffic off the public Internet or routes over private backbones. Yet **it does not prove the target account/bucket/tenant is yours if the endpoint/policy allows external resources**. Combine **resource ownership and identity-aware authorization**, especially on **multi-tenant cloud APIs**.

## 9. Signed URLs, Delegated Tokens, and Browser or Worker Uploads

Many designs avoid handing full cloud credentials to workloads, issuing **pre-signed upload URLs / SAS / delegated access tokens** instead. That narrows privilege, yet the upload path still requires governance.

### 9.1. Attributes That Must Be Bound

- **Recipient resource:** exact bucket/container/account, object key, or prefix.
- **Operation:** upload/write only; disallow list/delete or further delegation.
- **TTL:** tightly bounded to workflow duration, clock skew, and expected file size.
- **Content constraints:** content type, max bytes, checksums/tags where supported and enforced by the scheme.
- **Ownership/tenant:** is this workflow allowed to write to that data zone/tenant?
- **Replay/multi-use:** whether the URL permits reuse, overwrite, or multiple parts; restrict when sensitive.
- **Audit:** who issued the URL, for which object, under which workflow/approval, and who redeemed it.

**Not all signed URL schemes enforce Content-Length, payload hashes, or single-use identically.** Never assume a URL signature proves only DLP-clean data will follow. Verify **provider-specific signature semantics** and validate at the upload broker/object store where needed.

### 9.2. Dangerous Scenario

~~~text
Workload -> app broker: "Request upload grant for approved report"
App broker -> Workload: URL granted overly broad write rights or another account
Workload -> Storage API: Sends internal data to an externally owned account
~~~

To mitigate this, the broker must **resolve destinations from server-side policy/metadata**, never blindly signing client-supplied account IDs or buckets. A signed URL acts as a **bearer capability** while valid and must be safeguarded like a credential. Never log **full signed query parameters** into access logs, crash reports, traces, or tickets.

### 9.3. Pre-Upload Scan vs. Post-Upload Scan

| Approach | Best Fit | Weakness |
|---|---|---|
| **Pre-upload scan** | Content inspected in app/broker before crossing boundary | Race condition if file/payload changes post-scan; bind hash/version |
| **Inline streaming inspection** | Proxy sees plaintext with capable engine | Streaming/buffering/latency, unknown length, unsupported formats |
| **Upload to quarantine staging bucket** | Store ingests first, scans, then publishes to trusted consumer | Data already left workload; quarantine ownership/ACL/retention critical |
| **Post-upload asynchronous scan** | Classification/remediation without blocking inline | Does not prevent immediate leakage to external recipients |

**Post-upload scanning is not preventive DLP** once bytes reach an uncontrolled external recipient. Any quarantine bucket must reside inside an **approved trust boundary**, never forwarding data to third parties prior to inspection.

### 9.4. Proving the Scanned File Matches the Uploaded File

If an application scans File A yet swaps in File B on a later request, policy fails. Bind **object identity, exact byte/content hash, trusted upload broker, immutable staging object/version, and manifest**. Define **canonicalization, compression/transforms, encrypted containers, and hash algorithms**; hashing before transformations does not automatically match wire bytes.

## 10. Size, Rate, and Total Volume Limits: Do Not Conflate Them

**Upload limits** span multiple units and windows:

| Limit | Stops | Does Not Stop |
|---|---|---|
| **Max single request bytes** | Oversized single request | Many small requests, multipart |
| **Max object size** | Oversized stored object | Multiple objects or sessions |
| **Max part size / part count** | Multipart abuse and resource exhaustion | Total volume if aggregation missing |
| **Per-workload bytes/hour/day** | Total upload volume in window | Very small sensitive data leaks |
| **Per-destination/tenant quota** | Excessive transfers to a partner | Bypass via other destinations if uncovered |
| **Concurrency limit** | Simultaneous upload sessions | Rate/total bytes per individual session |
| **Rate limit bytes/s** | Bandwidth/egress bursts | Slow cumulative export over long durations |
| **Object write permission scope** | Writing to wrong account/bucket/prefix | Policy-violating content within allowed role |

### 10.1. Distinguishing MiB and MB

\[
1\ \mathrm{MiB} = 2^{20}\ \mathrm{bytes} = 1{,}048{,}576\ \mathrm{bytes}
\]

\[
1\ \mathrm{MB} = 10^6\ \mathrm{bytes}
\]

Hence **50 MiB = 52,428,800 bytes**; do not confuse with 50,000,000 bytes. When defining quotas, state explicitly whether values count **raw payload bytes, compressed bytes, logical object bytes, network packet bytes, or billed bytes**.

### 10.2. Per-Request Limits Alone Are Not Enough

Suppose policy caps uploads at **10 MiB/request**. Without an **aggregate quota**, a workload can send **100 requests × 9 MiB = 900 MiB** while passing every per-request check. Still, one small secret in the very first request remains an incident; quotas only limit scale/speed.

### 10.3. Sliding Windows and Token Buckets

Systems can cap **bytes per minute** by workload identity and recipient, paired with **token buckets** for controlled bursts. Ensure:

- Counters stay consistent **across proxies/replicas/regions**, preventing quota multiplication upon horizontal scaling.
- Quota keys bind **identity + resource/tenant + policy**, not source IP/NAT alone.
- Maintain **atomic accounting**, reserving/releasing appropriately on failure or retry to avoid erroneous double-counting.
- Specify **accounting for canceled uploads, retransmissions, chunked bodies, and parallel streams**.
- Prevent client retries from **exhausting legitimate quota** prematurely or bypassing limits via session resets.

### 10.4. Reading `Content-Length` Is Unreliable

HTTP requests may omit `Content-Length` or use **chunked encoding / HTTP/2 DATA frames**. At an L7 proxy, enforce limits on **actual streamed bytes**, cleanly terminating oversized streams. If full-body DLP buffering is needed, enforce **memory/disk quotas, timeouts, max decompression ratios**, and ensure sensitive payloads never spill into unmanaged buffers/storage.

### 10.5. Logical Bytes, Compressed Bytes, and Transfer Bytes

A 500 MiB CSV can compress to 50 MiB and upload in one request. Measuring **compressed transfer bytes** alone misrepresents **logical data size** or exported record count. True data-loss governance may require **data classification, row-level approvals, or logical record quotas**, not just wire byte counters.

## 11. Content DLP: What Is Detected and Where?

A DLP system may combine **regex/format detection, data dictionaries, exact data matching, fingerprinting, labels, structured schemas, ML classifiers, or data-owner policies**. No single method guarantees 100% detection of secrets/PII across every representation.

### 11.1. Candidate Inspection Points

| Point | Visible Data | Benefits | Risks/Limits |
|---|---|---|---|
| **App pre-serialization/encryption** | Fields/rows/tenant/labels | Understands business context and classification | Compromised app can skip checks |
| **Endpoint/workload DLP agent** | Files/processes/clipboard/network per support | Covers channels outside app code | Agent/OS privileges, overhead, privacy |
| **Upload broker** | Objects/metadata/payloads if broker handles bytes | Centralized enforcement by recipient/owner | Demands isolation, scaling, sensitive storage, identity |
| **Outbound TLS inspection** | HTTP contents post-decryption where permitted | Uniformly covers many apps | Cannot handle all TLS/pinning/QUIC; plaintext exposure risks |
| **Cloud storage staging** | Objects post-upload | Scans content before internal publication | Data already left workload; owner/trust boundary critical |
| **SaaS CASB/API** | Data inside SaaS per API scopes | Discovery and governance | Async lag, API coverage gaps, SaaS constraints |

### 11.2. Classification Is Not Authorization

An **Internal** label does not prove the exporter holds approval to send a file to a partner. Pair DLP with **tenant ownership, workflow approvals, and recipient authorization**. A file clean of PII regex matches may still carry **proprietary source code, custom keys, or business secrets**.

### 11.3. When Data Is Already Encrypted or Compressed

If an app encrypts archives prior to transmission, proxies see only **ciphertext** unless legitimately authorized to decrypt. Never claim complete content inspection just from reading TLS headers. Safer patterns:

1. **Scan prior to encryption** inside a trusted app/broker.
2. Bind **digest, object ID, and data classification** to the bytes transmitted.
3. Permit uploads only to **destinations inside approved trust boundaries**.
4. Block **unsupported archives/encrypted payloads** per policy or require manual review; track false positives explicitly.
5. Monitor egress flows **lacking content visibility**.

### 11.4. False Positives and False Negatives

Content scanners false-positive on **test fixtures with identifier-like numbers, de-identified datasets, or code snippets**, and miss **base64, screenshots, images, nested archives, or low-entropy secrets**. Maintain **approved test corpora, precision/recall metrics, human review, feedback loops, rule versioning, multilingual support**, and never train classifiers arbitrarily on unauthorized confidential data.

### 11.5. Block, Quarantine, Redact, or Alert-Only?

Use **BLOCK** for restricted data heading to unapproved external targets; **QUARANTINE** when review inside controlled storage is needed; **REDACT/TRANSFORM** when stripping specific fields preserves app semantics; **ALERT-ONLY** temporarily to measure rule impact or noncritical cases with defined owners and time limits. Never set alert-only on clear secret leaks to external destinations and call it prevention.

## 12. Multipart, Resumable, and Streaming Uploads: Quotas Must Span the Whole Transaction

A frequent design flaw checks **individual HTTP requests** while ignoring an **upload workflow** spanning multiple requests or a long-lived stream.

### 12.1. Multipart Object Upload

An application might execute:

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Report workload
    participant B as Upload broker / PEP
    participant S as Object store
    W->>B: Create upload session for approved object
    B-->>W: Upload ID / bounded capability
    loop Each part
        W->>B: Upload part N (bytes)
        B->>B: Validate identity, session, size and quota
        B->>S: Store authorized part
    end
    W->>B: Complete upload, part manifest
    B->>B: Check total object, DLP/provenance obligations
    B->>S: Finalize approved object
    S-->>B: Object version/status
    B-->>W: Result
~~~

This is a **logical model**, not the exact multipart protocol of every cloud store. If a workload is allowed **8 MiB per part**, it can finalize an **800 MiB** object across 100 parts unless policy aggregates across **upload ID, object key, recipient, workload, and window**.

### 12.2. Accounting Checkpoints

| Event | Control Required | Risk |
|---|---|---|
| Begin multipart upload | Workload identity, approved bucket/key, session TTL | Opening thousands of sessions to evade quotas |
| Upload part | Actual byte count, part number, total reserved/committed budget | Each part passes individually while aggregate exceeds cap |
| Retry part | Idempotent replacement/dedup and accounting semantics | Double-counting or uncounted retries |
| Complete upload | Parts manifest, object metadata, checksum, classification | Assembling parts into policy-violating object |
| Abort/timeout | Cleanup orphaned parts, release quota reservations, lifecycle | Storage leaks and inconsistent quota state |
| Server-side copy/compose | Resource actions and source/destination objects | Data moves across buckets bypassing app egress |

**Server-side `CopyObject`/compose/transfers** move data between buckets **without generating corresponding outbound workload bytes**. Protection belongs in **IAM/resource policies/object audits**, not egress gateway byte quotas alone.

### 12.3. Resumable Uploads

With resumable uploads, clients resume from an offset and reuse URLs/capabilities. Bind **upload session ID, object key, owner, expiry, allowed offset/range, and maximum total size**. If retries send overlapping byte ranges, define quota accounting consistently across **received bytes, committed bytes, and final object size** to prevent fraud or spurious lockouts.

### 12.4. gRPC Client Streaming and Bidirectional Streaming

In gRPC, one HTTP/2 connection carries **multiple streams**, and one RPC carries multiple messages. L4 proxies observe only TCP bytes; enforcing quotas per **RPC method and message** requires **L7 gRPC-aware proxies** or service-side logic. Never equate an HTTP/2 connection cap with a limit on **objects or microservice operations**.

### 12.5. WebSockets and Long-Lived TCP

WebSocket starts with an HTTP handshake, then **upgrades** into binary frames rather than HTTP requests. A proxy inspecting only the handshake URL **cannot automatically inspect subsequent frames**. Raw TCP, MQTT, SFTP, or custom protocols need **protocol-aware gateways** or endpoint enforcement; IP/port rate caps only throttle bandwidth without spotting leaked secrets.

### 12.6. QUIC/HTTP/3 and UDP

HTTP/3 uses QUIC over UDP. An egress proxy managing only **HTTP/1.1/TCP 443** cannot inspect **UDP/443** if network policies still permit it. You may need **egress UDP restrictions, compatible proxy support, or forcing applications onto approved transports**. Never assume blocking UDP/443 stops every bypass, as apps can fall back to TCP or alternate tunnels if routes remain open.

## 13. TLS, SNI, ECH, and Payload Visibility Limits

Some architectures try using **network firewalls or flow logs** to infer sensitive uploads inside **TLS**. This hits a hard ceiling: encryption hides payloads from points lacking keys/TLS termination.

~~~text
Application payload / object data
  |
  |  TLS encryption at app or proxy
  v
TCP/QUIC traffic on network
  |
  |  Flow log: source/destination, port, bytes, time, action
  |  Firewall L4: destination/rule; may miss HTTP path
  v
Remote TLS endpoint
~~~

### 13.1. What Each Layer Observes

| Observation Point | Commonly Visible | Cannot Conclude Alone |
|---|---|---|
| VPC flow log | IP/port/protocol/time/byte counts per source/sampling | HTTP method, bucket, PII fields, user |
| L4 network firewall | Destination, ports, route/rule metadata | Object key, JSON payload, content classification |
| TLS handshake metadata | SNI/ALPN/cert metadata depending on TLS version/ECH/inspection | Full URL/path/Host or exact application payload bytes |
| HTTP CONNECT proxy | CONNECT authority/destination and tunnel metadata | HTTPS request bodies inside tunnel unless decrypted |
| TLS-terminating L7 proxy | HTTP method/path/headers/body when authorized | Original app intent and full tenant auth absent backend context |
| Application pre-upload hook | Data labels, tenant, serialized body pre-TLS | Bypass paths in app skipping the hook |
| Object storage audit | Authorized object writes, bucket/key/bytes per provider | Sensitive content without scanning/classification |

### 13.2. ECH and SNI Are Not Identity or Resource Policies

**Encrypted ClientHello (ECH)** can hide the target server name inside TLS ClientHello depending on implementation. Even when firewalls see SNI, **SNI proves neither URL path, account/bucket, tenant, nor data type**. SNI policies must pair with **DNS/endpoint controls, object authorization, and workload identity**, tested against ECH and direct-IP clients.

### 13.3. TLS Inspection and Privacy Considerations

Performing TLS inspection beyond authorized scope or without justification breaks confidentiality expectations and introduces data risks:

- Proxies observe **tokens, credentials, PII, and business payloads**; require least privilege, encryption, access audits, and retention limits.
- Manage certificate trust/PKI cleanly; never disable client certificate validation.
- Apps using **certificate pinning, app mTLS, or end-to-end encryption** conflict with TLS interception.
- Where the organization lacks authority to read contents, favor **pre-upload data guards and resource-side restrictions** over forced decryption.
- Review **personnel scope, partners, jurisdictions/regions, contractual, and regulatory obligations**.

**Making content observable does not automatically make handling it safe.** DLP quarantines and logs must minimize proliferating extra copies of sensitive data.

### 13.4. Do Not Rely on One Port to Identify Uploads

HTTPS can run on ports other than 443; HTTP on 80 or custom ports; exports can traverse DNS, SSH/SFTP, custom TCP/UDP, VPN tunnels, or SaaS SDKs. **Blocking PUT/POST on port 443** misses alternate paths while breaking legitimate APIs. Control by **intent and resource**, backed by network default deny.

## 14. DNS, CDNs, SaaS, and Shared Cloud Provider Endpoints

Allowlisting **`api.example-saas.com`** may expose a multi-tenant service serving thousands of customers. If a workload can upload to that domain, could it write to a **personal workspace** using another API token?

### 14.1. Tiered Destination Controls

1. **DNS domain/IP blocking:** narrows reachability without identifying tenants.
2. **TLS hostname verification:** proves the peer controls the domain, not the tenant.
3. **SaaS tenant/workspace restriction:** app/proxy or SaaS API enforces exact organization ID.
4. **User/workload authorization:** tokens scoped strictly to company roles/resources, rejecting external tenants.
5. **Data-aware policy:** only compliant data categories leave.
6. **Per-object/tenant audit:** confirms which exact resource received the bytes.

### 14.2. CDNs/Shared IPs and SNI

Multiple domains share **the same CDN IP**, making IP reputation or wildcard allowlists insufficient. HTTP CONNECT tunnels may expose only the **TLS target** without distinguishing SaaS workspaces. Where tenant isolation is required, use **provider-supported tenant controls, SaaS APIs, capable CASB/SSE, or an upload broker**, verifying the tool sees true request/response headers rather than domain names alone.

### 14.3. DNS Proxies Cannot Block All Bypasses

DNS filtering can be bypassed via **IP literals, cached DNS, alternate resolvers, DoH/DoT, or service mesh DNS capture differences** while network routes stay open. Defense in depth requires **blocking direct network paths, permitting only approved resolvers/egress gateways, enforcing resource identity**, and real testing.

### 14.4. Redirects and Host Headers

HTTP clients may follow **3xx redirects** to other hosts. Forwarding **Authorization headers, signed URLs, or request bodies** to untrusted domains leaks data/secrets. Client SDKs and proxies should:

- Validate **redirect destinations** against allowlists on every hop.
- Strip **credentials and bodies** across unauthorized origin changes.
- Verify **TLS certificates/hostnames** post-redirect.
- Distinguish **client-supplied Host/authority headers** from the actual upstream connection used by the proxy.

Never trust an entire redirect chain merely because the initial URL passed validation.

## 15. Cloud Workloads: VMs, Kubernetes, Serverless, and CI/CD

Each environment presents distinct exit paths:

| Workload | Typical Egress Path | Protections Needed |
|---|---|---|
| **Kubernetes Pod** | Pod IP → CNI/sidecar → NAT/firewall/gateway | Pod/SA identity, NetworkPolicy, sidecar bypasses, secret mounts |
| **VM service** | NIC/SG/host firewall → NAT/proxy | Host/service identity, egress routes, process attribution |
| **Serverless function** | Managed networking/NAT/VPC connector/direct service API | Function execution role, managed egress limits, logging |
| **CI/CD runner** | Build tools → artifact registry/object store/external APIs | Short-lived credentials, dependency scripts, push permissions |
| **Batch/ETL worker** | Data warehouse/object storage → partner uploads | Dataset owner, volume, classification, export approval |
| **Service mesh service** | App → sidecar → egress gateway → Internet | Workload mTLS identity, mesh policy, L7 visibility, CNI bypass |
| **Managed agent/collector** | Telemetry exporter → SaaS provider | Field redaction, vendor contract, network destination control |

### 15.1. Cloud Object Storage: AWS, Azure, and Google Cloud

AWS S3, Azure Blob Storage, and Google Cloud Storage provide **IAM/resource-level access controls**, logging, and private connectivity per service. However, **policy syntax, access tokens, signed URL semantics, encryption, regional controls, and logs** differ. Always verify capabilities of the **exact provider/service/version** rather than copying one generic policy verbatim.

Key constraints to bind:

- **AWS:** IAM roles/sessions, bucket policies, account/bucket/key resources, object API actions, and supported network endpoint conditions.
- **Azure:** Managed identities/role assignments, storage accounts/containers, SAS/delegation scopes, supported network/private endpoint rules.
- **Google Cloud:** Workload Identity Federation/IAM principals, bucket object permissions, signed URLs/delegation, supported network/egress controls.

**Cloud credentials can authorize actions skipping egress gateways**, such as **server-side copy/replication**. Storage resource policies and audits must cover these operations.

### 15.2. Separating Environments and Tenants

A Dev CI runner should never hold rights to **write to a Prod reporting bucket** or access another tenant. Network rules setting Dev→Prod DENY narrow paths, yet API keys/cloud roles must also be **scoped by environment and resource** to stop exfiltration via allowed provider APIs.

### 15.3. Runtime Identity Differs from Image Pull Identity

**Image pull credentials** are used by nodes/runtimes to pull container images; application runtimes rarely need them. Never place registry admin keys inside container environment variables just to publish build artifacts. Use **dedicated service accounts/short-lived tokens** for uploads, separating read/pull from write/push.

### 15.4. Outbound Storage Within the Same Provider Still Counts as Egress

A VPC Pod writing to object storage over a **private endpoint** still moves data **across the application/namespace trust boundary**, even without traversing the public Internet. Apply recipient ownership, classification, and audit controls identically.

## 16. Designing an App-Side Upload Broker: Enforcing Before Data Leaves the Boundary

An **upload broker** is an intermediary service receiving export requests, checking policy, and executing or granting tightly bounded write capabilities to exact destinations. This pattern excels whenever rules cannot be expressed using CIDRs/ports alone.

~~~mermaid
flowchart TB
    W["Workload: export request"] --> A["Authn workload identity"]
    A --> B["AuthZ: data owner + recipient + action"]
    B --> C["DLP/label: classify approved payload"]
    C --> D["Quota: logical and transfer bytes"]
    D --> E{"All checks satisfied?"}
    E -- "No" --> X["DENY / review / controlled quarantine"]
    E -- "Yes" --> F["Write via narrowly scoped identity"]
    F --> G["Approved object store/partner"]
    G --> H["Object audit, checksum, completion"]
~~~

### 16.1. Server-Side Decisions Must Not Trust Client-Supplied Fields

Consider a request:

~~~json
{
  "report_id": "report-2026-11-28",
  "destination_alias": "approved-partner-a",
  "purpose": "daily-compliance-report",
  "requested_format": "csv"
}
~~~

**Never accept arbitrary client-supplied bucket/account URLs or `data_classification: 'Public'`.** Brokers must resolve **`destination_alias`** from an approved registry/config and verify report ownership, classification, and caller identity. In multi-tenant apps, derive **tenant ID** from trusted authentication context rather than the JSON body.

### 16.2. Stopping TOCTOU Between Inspection and Upload

**Time-of-check-to-time-of-use (TOCTOU)** arises when data is scanned/approved and then swapped before upload. Countermeasures include **immutable object versions, manifests/checksums, broker-owned staging storage, content hash bindings, and explicit publish steps**. Never stamp "DLP scan PASS" on File A and let any subsequent File B sharing that filename exit.

### 16.3. Request Identity and Idempotency

Reliable uploads track **workflow/request ID, object key, idempotency key, upload session ID, result code, and audit events**. On timeout retries, servers must distinguish **already committed** from **uncommitted** uploads to avoid duplicate objects or skewed quotas. Never retry side-effecting operations infinitely without idempotency guarantees.

### 16.4. Fail-Closed Choices When Classifiers Fail

If the DLP engine stops responding:

- **Restricted/confidential external uploads:** DENY or route to **internal quarantine** per policy.
- **Internal low-risk telemetry:** apply **minimal redaction plus alerts** if risk owners authorize it.
- **Critical backups:** continue only to **trusted internal backup vaults** under pre-designed exceptions, still never sending outward to unverified recipients.

**Failure policies must align with data sensitivity and impact**, with explicit owners and expirations. Never configure "DLP unavailable → allow all" and call it high availability.

## 17. Observability: Measuring Which Uploads, Where, and with What Evidence

No single log stream answers **"did a workload leak data?"** on its own. Correlate:

| Source | Visible | Cannot Prove by Default |
|---|---|---|
| CNI/VPC flow logs | IP/port/bytes/direction/time per capture point | HTTP upload success, bucket/object name, payload |
| Firewall/egress gateway | Rule/destination/action/volume, partial app metadata | Sensitive content if uninspected |
| L7 proxy access logs | Method/path/Host/status/bytes/identity when HTTP-visible | Committed object state or valid tenant payload |
| Workload/application logs | Export job ID, report owner, action, validation | That non-app network paths are blocked everywhere |
| Cloud IAM/STS audit | Role/session/token issuance and resource API calls | Exact data uploaded lacking object logging |
| Object store audit | Bucket/object/key/version, requester, operation status | Content classification without scanning |
| DLP scanner | Rules/labels/match categories, confidence, decision | Full content coverage when formats are unsupported |
| DNS resolver logs | Domain queries and timestamps | Whether TCP/HTTP reached that hostname or bucket |
| EDR/runtime telemetry | Process/network/secret access, workload anomalies | Business approval/data ownership |

### 17.1. Illustrative Normalized Record

~~~json
{
  "event_time": "2026-11-28T06:20:00Z",
  "request_id": "upload-example-1001",
  "workload_id": "prod-reports/report-writer",
  "tenant_pseudonym": "tenant-42",
  "source_region": "region-a",
  "destination_owner": "company-production",
  "destination_service": "approved-report-broker",
  "resource_alias": "compliance-reports",
  "operation": "upload",
  "classification": "Internal",
  "declared_bytes": 10485760,
  "observed_bytes": 10485760,
  "committed_object_bytes": 10485760,
  "decision": "ALLOW",
  "dlp_status": "SCAN_PASS",
  "policy_revision": "upload-prod-v3",
  "upload_status": "COMMITTED",
  "audit_completeness": "CONFIRMED"
}
~~~

This is a **synthetic schema**, not a real vendor API format. Separate **`declared_bytes`, `observed_bytes`, and `committed_object_bytes`** because they often diverge. **`DLP PASS`** also holds only within defined scan scope—never as absolute proof of harmlessness.

### 17.2. Counting Bytes at the Right Boundary

If a source NIC reports **50 MiB egress** and a NAT gateway reports **50 MiB**, never add them into **100 MiB sent**, because you may **double-count identical traffic**. If proxies **retry**, upstream bytes may exceed logical object size. Document clearly:

1. **Accounting point:** app logical payload, proxy forwarded, network transfer, or storage committed.
2. **Aggregation interval and sampling status.**
3. **Direction and NAT mapping.**
4. **Retry/multipart/parallel upload** semantics.
5. **Reconciliation with object audits** by request/object IDs.

### 17.3. Keep Logs Secure

Never write **raw Authorization headers, signed URL query strings, private keys, access tokens, full report bodies, unredacted DLP matches, or sample PII text** to general telemetry. Log **policy ID, classification label, match count/category, object alias/version, pseudonymous workload/tenant ID, and decision**. When DLP forensics require payloads, store evidence inside a **quarantine guarded by strict IAM, encryption, retention, and chain of custody**.

### 17.4. Alert on Logging Quality

If upload proxy metrics suddenly drop to 0 while NAT egress climbs, never assume "workloads stopped uploading". Suspect **proxy bypass, collector failure, lost log delivery permissions, or policy scope drift**. Monitor **log volume drift, collection errors, parser failures, ingestion lag, unmonitored paths, and object audit reconciliation**.

## 18. Threat Detection: Anomalous Uploads Are Not Always Exfiltration

**Network DLP monitoring** surfaces suspicious patterns, yet **cannot prove data theft** solely from IP/port/byte counts. Before declaring an incident, verify **workload owner, business schedule, data type, recipient, approval, upload outcome, and telemetry health**.

| Detection Hypothesis | Signal | Mandatory Cross-Check | Typical False Positive |
|---|---|---|---|
| **Upload to new destination** | Host/bucket/account absent from baseline | Asset inventory, partner onboarding, resource owner | Approved partner migrated regions |
| **Egress bytes spike** | Outbound volume exceeds workload baseline | Backup/ETL jobs, object audits, compression, retries | Release or planned migration |
| **Burst of small uploads** | Rapid stream of tiny requests/parts | Multipart workflow ID, DLP metadata, app intent | Telemetry batching, artifact chunks |
| **Off-window upload** | Data transfer outside normal schedule | Job scheduler, incident approvals, JIT grants | Delayed job cleared from queue |
| **Wrong tenant on shared SaaS** | Valid HTTP API targeting another workspace | SaaS tenant audit, signed recipient, role/scopes | Newly provisioned tenant post-migration |
| **Secret read followed by upload** | Secret store access + rising egress | Secret manager audit, process/action, destination | Routine credential rotation or valid backup |
| **DLP rule match** | Inspected payload matches sensitive pattern | Source classification, FP corpus, ownership | Test fixtures, synthetic strings |
| **Proxy logs vanish while NAT flows continue** | Zero proxy logs despite active egress | Collection health, bypass paths, route/policy edits | Logging outage, out-of-scope traffic |
| **Cloud server-side transfer** | Object copied to another bucket/account | Object audit, IAM/action, source and destination | Approved cross-account migration |
| **Export after IAM change** | New writer grant + object creation | Cloud audit, change ticket, data owner | Legitimate incident remediation |
| **Unknown protocol egress** | TCP/UDP outside allowlist | Workload spec, CNI, approved services | New dependency, monitoring agent |
| **Unusual upload failures** | Consecutive 4xx/5xx or quota DENYs | Retry logic, auth expiry, policy drift | Client bug, expired signed URLs |

### 18.1. Baselines by Workload and Data Type

A **backup worker** regularly uploads hundreds of GiB in scheduled windows; a **frontend API** should almost never upload database dumps. Applying one **500 MiB/day** threshold to both invites **false positives** and **false negatives**. Tailor baselines by:

- Workload/service/tenant/environment and credential source.
- Operation type: report upload, backup snapshot, artifact publish, telemetry.
- Destination organization/partner, account/bucket/workspace/region.
- Data sensitivity and content format.
- Batch schedules, deployments, and seasonal spikes.
- Quotas across logical bytes, transfer bytes, request counts, and errors.
- Sampling/log gaps and paths lacking L7 visibility.

### 18.2. Never Auto-Block Entire CIDRs from One Alert

One shared CDN or cloud platform IP serves many legitimate tenants. Blocking the whole IP after one suspicious flow can cause a **company-wide outage**, while attackers switch endpoints. Favor **narrowly scoped containment**: disable the exact **workload principal, recipient account, upload operation, object prefix, token, or session**, pairing network blocks only as warranted.

### 18.3. DLP Quality Metrics

Track:

| Metric | Alert When |
|---|---|
| DLP inspected bytes / eligible bytes | Inspection ratio drops or `unknown` rises |
| Unsupported content type/format | Workloads send rising volume of unscannable payloads |
| Proxy bypass egress count | Network flows lack matching proxy decisions |
| Upload bytes by workload and destination owner | Exceeds scoped baseline |
| Multipart open/aborted sessions | Unfinished parts pile up or quota reservations fail |
| Object owner/account mismatch | Writes target unapproved accounts |
| Policy DENY and override counts | Unexpected spikes or out-of-change exceptions |
| DLP engine latency and availability | Rules skipped due to timeouts or fallbacks |
| Scan false-positive rate | Excess manual reviews or teams disabling controls |
| Effective block verification | Unauthorized test uploads still succeed |

### 18.4. Keep Evidence Sources Independent Where Possible

Correlate **flow logs + proxy decisions + object audits + app/business job context + IAM/control-plane changes**. If every log trusts one client-supplied field, signals aren't independent. Equally, never cite a **quota DENY log** to assert no bytes escaped over an **alternate path**.

## 19. Case Study A: Prod Workload Sends Reports to an External Bucket

**Hypothetical scenario:** Service **`report-writer`** in namespace **`prod-reports`** exports daily results to object storage in the Production account. A configuration change lets clients pass an arbitrary **`destination_bucket`**. Egress filtering checks only the cloud provider's API domain, ignoring bucket ownership.

### 19.1. Why Do Multiple Layers Still Report ALLOW?

| Layer | Observation | Flaw |
|---|---|---|
| Pod NetworkPolicy | TCP/443 to provider API ALLOW | Blind to bucket/account |
| DNS/TLS | Official domain, valid cert | Authenticates provider, not tenant |
| Generic proxy | HTTP PUT/POST to allowed host | Does not verify bucket owner inside payload/path |
| Cloud role or signed URL | Permitted to write target bucket | Technical permission != business approval |
| DLP | Scan spots no PII patterns | File may contain business secrets or wrong recipient |
| Storage audit | Object created in external account | Evidence data exited trust boundary |

### 19.2. Threat/Data Flow

~~~mermaid
flowchart LR
    A["Prod report-writer"] --> P["Generic egress proxy: allowed host"]
    P --> API["Cloud storage shared API"]
    API --> C["Company bucket: expected"]
    API --> U["Other account bucket: observed"]
    I["Workload credentials / delegated URL"] -. "Object write authorization" .-> U
~~~

### 19.3. Investigation and Remediation

1. Establish exact **UTC timeline, workload identity, job ID, app config revision, destination bucket/account, and object version**.
2. Inspect **storage audits** (where legally authorized) to confirm committed object creation and byte counts rather than relying solely on egress flows.
3. Determine **data classification, data owner, and partner approval**; never accept provider hostname as proof of ownership.
4. Revoke **delegated URLs, temporary credentials, or resource policy grants** allowing external writes; let only the broker generate approved recipients.
5. Scope IAM to exact **bucket/account/prefix** and restrict egress routes; enforce **server-side destination resolution**.
6. Verify **company bucket ALLOW**, **external bucket DENY**, **direct API bypass DENY**, and **multipart/server-side copy**.
7. If exposure is confirmed, coordinate with **incident commander and data/privacy/legal owners**; never paste leaked files into public tickets.

### 19.4. Lesson

**A cloud provider API is a network endpoint, not a single recipient.** Multi-tenant services demand **recipient identity and resource-scoped permissions** in IAM/application layers alongside network controls.

## 20. Case Study B: Multipart Upload Bypasses Single-Request Limit

**Hypothetical scenario:** Policy blocks files over **10 MiB/request**. A batch worker uploads to an approved endpoint via SDK multipart at **9 MiB per part**. One job uploads **120 parts**, pushing roughly **1,080 MiB** through the gateway within one hour. Every individual request logs ALLOW.

### 20.1. Separating Volume from Content

\[
120 \times 9\ \mathrm{MiB} = 1080\ \mathrm{MiB} \approx 1{,}055\ \mathrm{GiB}
\]

This represents **hypothetical transferred content volume**, not automatic proof of exfiltration. The job may be uploading valid artifacts, yet **any aggregate volume policy** failed to enforce.

### 20.2. Common Mistakes

- Proxy checked only **per-request `Content-Length`**.
- **Multipart upload ID** wasn't bound to user/workload/recipient.
- Each Pod replica held independent quotas, multiplying the **effective budget by N replicas**.
- Part retries caused **double-counting** or skipped accounting.
- DLP scanned individual parts rather than the **reassembled logical object**.
- Uploads switched to **HTTP/2 streaming**, hiding object boundaries from L4 gateways.

### 20.3. Fixing with Workflow-Wide Policy

1. Bound **per-part, per-object, per-workload/hour, and per-recipient** limits aligned to business goals.
2. Maintain a **consistent quota ledger** or reservation/commit store with proper concurrency controls.
3. Tie **upload session ID/object key/tenant** together and abort transfers breaching aggregate limits.
4. Permit **`Complete` upload** only after payload/manifest validation passes.
5. For sensitive data, require classification/scans **on the logical object or pre-partition** with integrity binding.
6. Test 9 MiB **ALLOW while within budget**, 11 MiB per-request **DENY**, aggregate multipart overflow **DENY**, idempotent retries, and abort cleanup.

### 20.4. Lesson

**Max request size is not an upload cap.** Multipart/chunking, retries, multi-replica scaling, and streaming demand **cross-request accounting**—and sound quotas still never substitute for content and recipient checks.

## 21. Case Study C: Telemetry Accidentally Exports Tokens to a Third-Party SaaS

**Hypothetical scenario:** An API service adopts a new telemetry SDK. On backend errors, the SDK captures **entire HTTP headers and bodies** and forwards them to an observability SaaS already allowlisted on outbound TCP/443. Nobody meant to exfiltrate files, yet **bearer tokens and personal data** appear inside telemetry.

### 21.1. Why Egress Allowlists Missed It

The SaaS endpoint is an **approved destination**, and outbound TLS works normally. Flow logs see only IP/port/bytes; ingress WAFs don't see how the app **copies incoming headers into outbound telemetry payloads**. Protection requires **data minimization and log redaction** at telemetry emission or inside a content-aware broker.

### 21.2. What to Collect

| Source | Value |
|---|---|
| App release/dependency audit | Telemetry SDK version, header/body capture flags |
| App log/trace schemas | Presence of raw `Authorization`/`Cookie`/query params |
| SaaS tenant audit | Workspace, ingestion events, retention, exports, access logs |
| SIEM/DLP | Synthetic token marker detection, classification alerts |
| IAM/secret manager | Potentially exposed tokens, scopes, expiries, revocation |
| Cloud/network flows | Timing and SaaS destination (not exact leaked payload) |

### 21.3. Response

1. Disable **unsafe capture** or switch to field-allowlisted telemetry with change records.
2. Lock down SaaS log read permissions and execute **deletion/exposure containment** per policy, including copies/backups.
3. Identify **exposed credentials** via restricted forensic review, revoke/rotate within scope; never copy raw tokens into tickets.
4. Audit API identity/session misuse rather than assuming "unexploited" from clean network alerts.
5. Add **schema redaction tests using fake token markers** in staging ahead of every SDK update.
6. Enforce **approved telemetry fields, retention, tenant isolation, and data residency**.

### 21.4. Lesson

**Data loss happens over approved paths in tiny volumes.** Network quotas and domain allowlists cannot replace **pre-serialization data hygiene, log redaction, and SaaS tenant governance**.

## 22. Case Study D: Proxy Policy Bypassed After Sidecar/IPv6 Rollout

**Hypothetical scenario:** Platform engineering mandates an egress gateway for all uploads. After enabling dual-stack networking, some Pods connect directly to an external IPv6 address; those requests vanish from proxy logs. IPv4 NAT dashboards stay flat, leaving SOC unaware of the shift.

### 22.1. Hypotheses to Verify

| Symptom | Hypothesis | Evidence |
|---|---|---|
| IPv6 egress bytes rise | CNI/routes/policies lack IPv6 rules | IPv6 VPC/CNI flow logs, effective routes |
| Missing egress proxy logs | Direct bypass, capture exclusion, or log drop | Sidecar config, CNI rules, proxy health |
| New DNS AAAA records | Clients prefer IPv6 over IPv4 | Resolver caches, client connection metadata |
| App continues working | External endpoint reachable bypassing gateway | TLS peer, destination identity, object audits |
| Uneven sidecar injection | Old Pods unrolled or mutating webhook failed | Effective Pod specs, capture readiness |

### 22.2. Control and Verification

1. Inventory **IPv4/IPv6 routes, egress gateway enforcement, DNS AAAA, network/firewall rules, and hostNetwork/node-level paths**.
2. Verify **traffic actually traverses the proxy** instead of trusting a `"mesh enabled"` annotation.
3. Apply **network default deny** across every active IP family and network scope, opening only valid gateways/brokers.
4. Test **allowed gateway upload**, **direct IPv4/IPv6 DENY**, and **DoH/alternate resolvers** if inside the threat model.
5. Reconcile **proxy logs, CNI/flow logs, and destination object audits** before/after rollouts.
6. Fix narrow config gaps, canary changes, and ensure rollbacks don't reopen unauthorized uploads.

### 22.3. Lesson

**Gateway policies protect only flows that actually pass through the gateway.** Validate **data-plane enforcement** rather than control-plane routes alone, covering **IPv4, IPv6, mesh exclusions, direct IPs, and cloud-managed egress**.

## 23. Runbook: Detecting, Containing, and Investigating Unauthorized Uploads

### 23.1. Distinguishing Three Goals

1. **Prevention:** Stop policy-violating uploads **before bytes leave the trust boundary**, wherever enforcement points can inspect and decide.
2. **Containment:** Once anomalies occur, curb ongoing uploads via scoped **identity/resource/network restrictions**.
3. **Investigation and recovery:** Scope affected data/destinations, preserve evidence, restore valid workflows, and close bypasses.

**A post-incident network block cannot erase data already received externally.** If objects committed to an external bucket, engage incident/data-owner/legal/privacy procedures; never delete audit trails or upload additional data to "test".

### 23.2. Decision Workflow

~~~mermaid
flowchart TD
    A["Anomalous upload alert / DLP match"] --> B["Verify source, workload, data classification"]
    B --> C{"Recipient / operation violates policy?"}
    C -- "Unclear" --> D["Correlate object audit, broker, and app workflow"]
    D --> C
    C -- "No" --> E["Approve/close with baseline, monitor"]
    C -- "Yes or verified leak" --> F["Contain: narrow identity/resource/network scope"]
    F --> G["Preserve logs, trace signed URL and object version"]
    G --> H["Classify exposure, owner, and recipient"]
    H --> I["Revoke/rotate, close bypass, remediate"]
    I --> J["Test authorized ALLOW and unauthorized DENY"]
    J --> K["Restore workflow, postmortem, and owners"]
~~~

### 23.3. Detailed Operational Steps

**Step 1 — Pin down the exact entity.** Record **cloud account/project/subscription, cluster/namespace/Pod UID or VM/function ID, ServiceAccount/IAM role, job ID, UTC window, data owner, and classification**. Never attribute solely by shared NAT public IP or recycled Pod IP.

**Step 2 — Assess observability quality.** Are flow logs sampled? Are proxy logs complete? Is object audit enabled on that bucket? Does DLP see plaintext or metadata only? Are pipelines lagging or broken? Label findings **observed/estimated/unknown**.

**Step 3 — Identify the real destination.** Look past **Host/IP**. Establish **SaaS tenant, cloud account, bucket/container, object key/version, region, signed URL issuer, and resource policy** wherever evidence exists.

**Step 4 — Identify the data.** Favor trusted **metadata/data owner/classification**; inspect payloads only within authorized bounds, minimizing PII/secret exposure and storing evidence securely. Compare **hashes/object versions** if pre-upload scanning ran.

**Step 5 — Contain selectively.** Revoke wrong-bucket **`PutObject`** permissions, revoke delegated URLs/tokens where supported, trim workload privileges, block direct egress paths, and quarantine Pods/jobs/identities proportionally. Avoid blocking entire cloud provider IPs or shutting down Internet access for unrelated apps when narrower surgical options exist.

**Step 6 — Reconcile completion.** Distinguish **attempt, gateway accepted, bytes forwarded, upload completed, object created, object copied, and recipient accessed**; never treat HTTP 200 at a proxy as object commit when separate `Complete` calls exist.

**Step 7 — Restore approved workflows.** Issue freshly scoped credentials, reinstate approved routes/exceptions, verify **ALLOW approved data/object** and **DENY unapproved data/destination**, measure latency/throughput, and confirm telemetry.

**Step 8 — Postmortem.** Record policy owners, IAM/capture/scan gaps, detection latency, affected recipients/data, false positives, remediation items with deadlines, and regression tests.

### 23.4. Role Split

| Role | Responsibilities |
|---|---|
| **Incident commander / SOC** | Coordinates risk triage, severity, evidence, and containment |
| **Data owner / privacy** | Data classification, approved recipients, notification duties |
| **Application owner** | Export workflows, job identity, business SLIs, retries/idempotency |
| **Cloud/IAM team** | Cloud roles, bucket/account/resource policies, token/URL revocation |
| **Network/platform team** | CNI, firewalls, egress gateways, routes, direct paths, IPv4/IPv6 |
| **DLP/security engineering** | Scan coverage, rule accuracy, quarantine, false-positive triage |
| **Legal/compliance** | Statutory/contractual/retention/notification compliance |

### 23.5. Incident Record Template

~~~text
INCIDENT / CHANGE ID:
OWNER / APPROVAL / UTC WINDOW:
WORKLOAD ID / POD UID / SERVICEACCOUNT / CLOUD ROLE:
SOURCE ENV / CLUSTER / ACCOUNT / IP FAMILY:
RECIPIENT CLOUD ACCOUNT / SAAS TENANT / BUCKET / OBJECT:
DATA CLASSIFICATION / OWNER / APPROVED PURPOSE:
OBJECT HASH/VERSION OR SENSITIVE EVIDENCE REFERENCE (NO PAYLOAD):
TRANSPORT: HTTPS, CONNECT, gRPC, multipart, server-side copy:
NETWORK POINT: CNI, gateway, firewall/NAT, flow log:
POLICY: revision, IAM grants, upload quotas, DLP rule:
OBSERVATIONS: request, bytes forwarded, scan result, object commit:
CONFIDENCE / LOG COVERAGE / KNOWN GAPS:
CONTAINMENT: identity, recipient, gateway, routes, revocation:
ALLOW/DENY REGRESSION / BUSINESS SLI / SAFE ROLLBACK:
PENDING ACTIONS / RESPONSIBLE OWNERS:
~~~

### 23.6. Limits of Revocation

Deleting a Pod or disabling a workload identity **does not delete data already uploaded**. Token revocation can lag due to **TTLs, verifier caches, or external STS sessions**. Recipients may copy objects downstream immediately. Reports must separate **new upload paths blocked**, **old credentials verified rejected**, **data outside control**, and **unknown scope**.

## 24. Offline Python Lab: Deciding Uploads by Workload and Recipient

This lab **opens zero sockets, scans zero IPs, calls zero cloud APIs, reads zero files, transfers zero data, and uses no real secrets**. All inputs are illustrative in-code data objects. Goal: test **policy evaluation order**, distinguish **DENY reasons (permission/data/recipient/quota)**, and never trust an upload just because it fits under a size cap.

### 24.1. Inputs

Each **`UploadRequest`** carries fields assumed verified upstream:

| Field | Role | Limitation |
|---|---|---|
| `workload` | Identity from an assumed trusted source | Code does not verify token signatures |
| `destination_owner` | Approved cloud account/SaaS tenant | Code does not query provider ownership |
| `object_prefix` | Permitted object scope | Code does not execute real IAM |
| `data_class` | Assumed trustworthy classification label | Code does not run real DLP |
| `requested_bytes` | Intended **logical upload** size | Code does not stream/count actual bytes |
| `used_bytes_this_hour` | Consumed volume in assumed accounting window | Code lacks distributed atomic ledger |
| `dlp_status` | Simulated `PASS`/`BLOCK`/`UNKNOWN` | Code does not inspect content |
| `tls_verified` | Assumed peer verification status | Code performs no TLS handshake |
| `authorized` | Workload write permission grant | Not proof of external IAM |

### 24.2. Illustrative Python 3.10+ Source Code

~~~python
from dataclasses import dataclass, replace
from enum import Enum


MIB = 1024 * 1024
MAX_REQUEST = 50 * MIB
MAX_HOURLY = 200 * MIB


class Decision(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REVIEW = "REVIEW"


@dataclass(frozen=True)
class UploadRequest:
    workload: str
    destination_owner: str
    object_prefix: str
    data_class: str
    requested_bytes: int
    used_bytes_this_hour: int
    dlp_status: str
    tls_verified: bool
    authorized: bool


APPROVED_WORKLOAD = "prod-reports/report-writer"
APPROVED_OWNER = "company-production"
APPROVED_PREFIX = "reports/daily/"
APPROVED_CLASSES = {"Public", "Internal"}


def evaluate(request: UploadRequest) -> tuple[Decision, str]:
    # Hard denials come first. A small file cannot bypass authorization.
    if not request.authorized:
        return (Decision.DENY, "NO_WORKLOAD_PERMISSION")

    if request.workload != APPROVED_WORKLOAD:
        return (Decision.DENY, "UNAPPROVED_WORKLOAD")

    if request.destination_owner != APPROVED_OWNER:
        return (Decision.DENY, "UNAPPROVED_RECIPIENT")

    if not request.object_prefix.startswith(APPROVED_PREFIX):
        return (Decision.DENY, "OBJECT_PREFIX_NOT_ALLOWED")

    if not request.tls_verified:
        return (Decision.DENY, "TLS_PEER_NOT_VERIFIED")

    if request.data_class not in APPROVED_CLASSES:
        return (Decision.DENY, "DATA_CLASS_NOT_ALLOWED")

    if request.requested_bytes < 0 or request.used_bytes_this_hour < 0:
        return (Decision.DENY, "INVALID_ACCOUNTING")

    if request.requested_bytes > MAX_REQUEST:
        return (Decision.DENY, "REQUEST_SIZE_EXCEEDED")

    if (
        request.used_bytes_this_hour + request.requested_bytes
        > MAX_HOURLY
    ):
        return (Decision.DENY, "HOURLY_BUDGET_EXCEEDED")

    if request.dlp_status == "BLOCK":
        return (Decision.DENY, "DLP_BLOCK")

    if request.dlp_status != "PASS":
        # Never silently equate unsupported/timeout with a clean scan.
        return (Decision.REVIEW, "DLP_NOT_VERIFIED")

    return (Decision.ALLOW, "POLICY_CHECKS_PASSED")


base = UploadRequest(
    workload="prod-reports/report-writer",
    destination_owner="company-production",
    object_prefix="reports/daily/2026-11-28.csv",
    data_class="Internal",
    requested_bytes=10 * MIB,
    used_bytes_this_hour=50 * MIB,
    dlp_status="PASS",
    tls_verified=True,
    authorized=True,
)

cases = {
    "approved": base,
    "wrong_owner": replace(base, destination_owner="external-account"),
    "wrong_workload": replace(base, workload="dev/debugger"),
    "secret_data": replace(base, data_class="Restricted"),
    "too_large": replace(base, requested_bytes=51 * MIB),
    "hourly_quota": replace(
        base,
        used_bytes_this_hour=195 * MIB,
    ),
    "dlp_unknown": replace(base, dlp_status="UNKNOWN"),
    "dlp_block": replace(base, dlp_status="BLOCK"),
    "no_permission": replace(base, authorized=False),
}

for label, item in cases.items():
    decision, reason = evaluate(item)
    print(label, decision.value, reason)

assert evaluate(cases["approved"])[0] == Decision.ALLOW
assert evaluate(cases["wrong_owner"])[1] == "UNAPPROVED_RECIPIENT"
assert evaluate(cases["wrong_workload"])[0] == Decision.DENY
assert evaluate(cases["secret_data"])[1] == "DATA_CLASS_NOT_ALLOWED"
assert evaluate(cases["too_large"])[1] == "REQUEST_SIZE_EXCEEDED"
assert evaluate(cases["hourly_quota"])[1] == "HOURLY_BUDGET_EXCEEDED"
assert evaluate(cases["dlp_unknown"])[0] == Decision.REVIEW
assert evaluate(cases["dlp_block"])[0] == Decision.DENY
assert evaluate(cases["no_permission"])[0] == Decision.DENY
~~~

Expected output:

~~~text
approved ALLOW POLICY_CHECKS_PASSED
wrong_owner DENY UNAPPROVED_RECIPIENT
wrong_workload DENY UNAPPROVED_WORKLOAD
secret_data DENY DATA_CLASS_NOT_ALLOWED
too_large DENY REQUEST_SIZE_EXCEEDED
hourly_quota DENY HOURLY_BUDGET_EXCEEDED
dlp_unknown REVIEW DLP_NOT_VERIFIED
dlp_block DENY DLP_BLOCK
no_permission DENY NO_WORKLOAD_PERMISSION
~~~

### 24.3. Interpreting Results Accurately

- **ALLOW** is strictly the simulated policy function's verdict; it does not prove an object actually uploaded.
- **REVIEW** means **not permitted to export yet**, routed to review/quarantine per policy, **never an implicit ALLOW**.
- **DENY `wrong_owner`** illustrates that hostname/port/TLS alone cannot establish destination ownership.
- **DENY `secret_data`** triggers even on a **10 MiB** file because small size never excuses restricted sensitivity.
- **DENY `hourly_quota`** combines 195 MiB consumed + 10 MiB new = 205 MiB, breaching the illustrative 200 MiB cap.

### 24.4. Essential Limitations

1. **No real resource ownership validation:** `destination_owner` and `authorized` are trusted before invocation.
2. **Unaware of multipart/chunked streaming:** `requested_bytes` is purely self-declared metadata.
3. **No concurrency/atomic accounting:** concurrent requests could read stale `used_bytes` and exceed real quotas.
4. **No plaintext scanning**, archive/compression parsing, redirects, TLS pinning, ECH, or gRPC inspection.
5. **Does not implement cloud IAM, K8s NetworkPolicy, EDR/SIEM, DLP scanners, or ZTNA.**
6. **Lacks tenant/recipient/account windowed quotas** beyond one synthetic field.
7. Prefix string matching here **is not canonical resource validation**: production code must enforce provider canonical bucket/key encoding and path semantics against ambiguity.
8. **Lacks workflow approvals/JIT, signed URLs, object commit/rollback, classification provenance, or versioning.**

### 24.5. Extension Exercises

1. Add **logical bytes, transfer bytes, and committed bytes** and explain how compression/retries separate them.
2. Add a **multipart session ID**, enforcing quotas across parts through object completion.
3. Add **tenant-specific budgets**, with separate approved recipients and data owners per tenant.
4. Add **UTC event timestamps**, token validity/TTL, and policy revisions for incident timelines.
5. Add **DLP `NOT_SUPPORTED`/`ERROR`**, enforcing fail-closed behavior on restricted data.
6. Add a **server-side copy operation** generating zero workload egress bytes yet still checked against account/object policies.
7. Add an **idempotency key** and simulate non-double-counting retries.
8. Simulate **IPv4/IPv6 direct egress bypass** with a boolean `effective_gateway_enforced`, without creating live sockets.
9. Emit audit records containing only **decision reason/category**, stripping payloads/tokens.
10. Write an **ALLOW/DENY test suite** covering every hard-deny rule and the false-positive review path.

## 25. Egress/Upload Control Test Matrix

These cases apply to **authorized labs, staging environments, or owner-approved resources**. Use **synthetic data and organization-owned test endpoints**; never feed production PII, private keys, or live records into external endpoints to "test DLP". Tests touching **firewalls, routes, credential revocation, API uploads, or DR** require approvals, scope, quotas, business SLIs, and safe rollback.

| Test ID | Scenario | Expected Result/Evidence |
|---|---|---|
| EG-01 | `report-writer` with valid identity | ALLOW approved Internal report upload to approved broker |
| EG-02 | Dev workload sharing same network egress | DENY via workload/resource authorization |
| EG-03 | ServiceAccount lacking object write permission | DENY at IAM/resource API despite reachable network |
| EG-04 | Prod `report-writer` targets external account bucket | DENY by owner/account, not Host alone |
| EG-05 | Workload sends Restricted data even at 1 KiB | DENY per data policy; small quotas don't replace DLP |
| EG-06 | DLP scanner returns `UNKNOWN`/timeout | REVIEW/quarantine or DENY per sensitivity; never auto-ALLOW |
| EG-07 | DLP rule matches fake synthetic secret | DENY with audit category; never log raw marker in production logs |
| EG-08 | Valid Internal file upload | ALLOW only after classification and recipient validation |
| EG-09 | Device/Pod changes IP while keeping identity | Identity-based policy holds with historical mapping |
| EG-10 | NAT public IP shared across multiple workloads | Never attribute uploads to one Pod purely from NAT IP |
| EG-11 | Kubernetes egress default deny | Direct outbound unknown IP/port DENY when CNI enforces |
| EG-12 | Pod → approved upload broker TCP/443 | ALLOW; broker performs authentication/authorization |
| EG-13 | DNS resolution via approved resolver | Necessary ALLOW; do not open all TCP/443 from Pods |
| EG-14 | Direct DNS to unauthorized resolver | DENY under egress policy |
| EG-15 | DoH/DoT alternate resolver | Creates no bypass path if outside approved egress |
| EG-16 | Direct Pod IP / external IP literal upload | DENY unless routed through broker/gateway |
| EG-17 | IPv6 AAAA/destination | IPv6 egress enforces policy equivalent to IPv4 |
| EG-18 | `hostNetwork` workload | Separate enforcement verified; never assume Pod policy covers it |
| EG-19 | Sidecar/egress gateway route missing | Workload fails closed instead of falling back to direct Internet |
| EG-20 | HTTP CONNECT proxy to allowed provider | Never equate CONNECT ALLOW with clean upload contents |
| EG-21 | HTTPS redirect to unapproved hostname | DENY redirect target; strip Authorization token |
| EG-22 | Valid SNI with different HTTP authority/recipient | Policy never trusts SNI alone to identify buckets |
| EG-23 | TLS peer verification fails | DENY; never work around with `insecureSkipVerify` |
| EG-24 | ECH/unknown SNI metadata | Enforce approved destination/resource controls; never default ALLOW |
| EG-25 | HTTP PUT inside approved workflow | ALLOW if identity, class, recipient, and quota pass |
| EG-26 | HTTP POST JSON with fake Restricted field | DLP/app policy DENY despite lacking filename |
| EG-27 | PATCH, WebSocket, gRPC streaming | Exact method/protocol policies hold; unknowns cannot bypass |
| EG-28 | HTTP/2 multiplexed streams | Quotas track requests/streams accurately, not just TCP connections |
| EG-29 | HTTP chunked without `Content-Length` | Actual streamed bytes measured/capped where proxy supports |
| EG-30 | 51 MiB single request against 50 MiB cap | DENY by true byte count, not client header claims |
| EG-31 | 100 valid multipart parts exceeding aggregate budget | DENY/abort via aggregate object/workload quota |
| EG-32 | Resuming upload from older offset | Respects object/session quota and preserves recipient |
| EG-33 | Part retry after network timeout | Accurate idempotency/accounting without bad double-counting |
| EG-34 | Parallel replicas uploading concurrently | Atomic/shared quota does not multiply across replicas |
| EG-35 | Mid-transfer multipart abort | Cleans up orphaned parts, releases quota reservations, logs status |
| EG-36 | High-compression ratio payload | Logical size/scanning not inferred purely from compressed wire bytes |
| EG-37 | Encrypted archive unreadable by DLP | `UNKNOWN`/REVIEW or DENY per policy |
| EG-38 | Scanned content altered pre-upload | Hash/object version binding catches TOCTOU |
| EG-39 | Expired signed upload URL | DENY at resource; no unbounded validity |
| EG-40 | Out-of-allowlist bucket/account requested for signed URL | Broker DENY before issuance; reject arbitrary client targets |
| EG-41 | URL/query string carries credentials | Raw signed query parameters scrubbed from logs/traces |
| EG-42 | Server-side `CopyObject`/compose to another account | Resource policy DENY; object audit spots despite tiny Pod egress |
| EG-43 | Cloud private endpoint targeting external tenant | Never default ALLOW just for private network traversal |
| EG-44 | Correct SaaS domain but wrong workspace | SaaS tenant restriction/resource auth DENY |
| EG-45 | Telemetry SDK exports raw Authorization header | Redact pre-upload; validate with controlled synthetic tokens |
| EG-46 | Object store PUT accepted before multipart Complete | Do not falsely record committed object success |
| EG-47 | Proxy returns 200 yet object store errors | Audit separates forwarded bytes, object commit, app outcome |
| EG-48 | VPC flow logs sampled/skipped | Investigation notes blind spots; never assumes zero traffic |
| EG-49 | NAT shows bytes while proxy logs are blank | Flags bypass or collector/logging failure |
| EG-50 | Cloud role/bucket policy modified out-of-band | Audit/alert and owner-driven entitlement review |
| EG-51 | Policy failover to DR region | Sync approved recipients, keys, egress routes, IPv6, logs |
| EG-52 | Quota/DLP engine outage | Approved failure policy avoids wildcard fail-open |
| EG-53 | DLP false positive on synthetic clean file | Time-bound review/exception; never disable Prod scanning globally |
| EG-54 | Credential or signed URL revoked | New object writes DENY per provider semantics |
| EG-55 | Legitimate batch growth hits quota | Formal workflow requests approval/tuning instead of ad-hoc YAML edits |
| EG-56 | Production export post-policy rollout | Approved workflow ALLOW; threat-model bypasses DENY |
| EG-57 | Data owner lowers/raises runtime classification | DLP/job re-evaluates rather than trusting stale cached labels forever |
| EG-58 | Proxy product log schema version changes | Parser alerts; decision telemetry doesn't silently default ALLOW |
| EG-59 | Proxy inspects privacy-sensitive account traffic | Policy/consent/retention, tight scope, protected log access |
| EG-60 | Incident recovery of upload broker | Object audit reconciliation plus passing ALLOW and DENY checks |

### 25.1. Sample Test Record

~~~text
TEST / CHANGE ID / OWNER / APPROVER:
ENV / CLUSTER / NAMESPACE / POD UID / IAM PRINCIPAL:
WORKLOAD ID / DEPLOYMENT VERSION / DATA OWNER:
RECIPIENT SERVICE / ACCOUNT / TENANT / BUCKET / OBJECT:
DATA LABEL / CLASSIFICATION / APPROVED PURPOSE:
PROTOCOL: HTTP, gRPC, WS, TCP, QUIC, object API:
REQUEST/UPLOAD ID / PART / OBJECT VERSION:
EXPECTED MAX REQUEST, MAX OBJECT, HOURLY BUDGET:
NETWORK ENFORCEMENT: CNI / SG / EGRESS PROXY / IPv4/IPv6:
APPLICATION, DLP, IAM, RESOURCE POLICY REVISIONS:
EXPECTED ALLOW/DENY/REVIEW:
OBSERVED: request bytes, forwarded bytes, committed bytes:
OBJECT AUDIT / PROXY LOG / FLOW LOG / DLP DECISION:
LOGGING QUALITY AND TIMESTAMPS UTC:
ACTUAL RESULT / GAP / FALSE POSITIVE:
ROLLBACK, RETEST, REMEDIATION, BUSINESS SLI:
~~~

### 25.2. Tests That Never Substitute for One Another

- **ALLOW app→broker** does not prove **DENY app→direct Internet IP**.
- **DENY external hostname** does not prove **DENY external bucket under the same provider hostname**.
- **DLP PASS on plaintext** does not prove ciphertext/archives are inspected.
- **Small HTTP request pass** does not prove a multipart workflow stays under quota.
- **Flow log ACCEPT** does not prove storage objects were committed.
- **Proxy deny log** does not prove alternate IPv6/managed cloud API paths are blocked.
- **Narrow IAM permissions** do not prove the app de-identified data before upload.

## 26. Reference Deployment Models by Sensitivity Tier

### 26.1. Three Illustrative Profiles

| Capability | Internal Telemetry | CI Artifact | Customer Confidential Export |
|---|---|---|---|
| Workload identity | Dedicated telemetry role | Dedicated CI job identity | Dedicated approved export role |
| Destination | Approved observability tenant | Company registry/project | Specific partner/bucket/account |
| Content policy | Schema allowlist, token redaction | Artifact signing/scan provenance | Data owner approval + pre-upload DLP |
| Network policy | Collector-only egress | Registry/broker-only egress | Broker-only; direct egress DENY |
| Quota | Rate and volume by workload | Object size/repo and daily budget | Object/recipient/session and approval cap |
| Resource auth | SaaS tenant restriction | Repository push only | Restricted account/object/prefix write |
| TLS | Verified server peer | Verified registry + scoped credential | Verified endpoint and optionally mTLS |
| Audit | Fields/volume without payload | Artifact digest, builder, registry event | Object version, approval, classification, provenance |
| Failure response | Bounded queue/redact/drop per policy | Idempotent retries | Quarantine/DENY if classification unavailable |

### 26.2. Rollout Sequence

1. **Discovery:** Inventory workloads, outbound destinations, cloud accounts, APIs, telemetry collectors, backup targets, and egress paths.
2. **Data classification:** Identify data owners, data categories, approved exports, and permitted destinations.
3. **Identity:** Provision dedicated IAM/ServiceAccount/mesh identities per workload/environment.
4. **Bounded observe-only phase:** Collect metadata, map legitimate flows and false positives; keep raw sensitive payloads out of SIEM.
5. **Destination restriction:** Block unknown egress at CNI/cloud firewalls while opening required broker/gateway paths.
6. **Resource policy:** Constrain object store/SaaS tenants and API actions by owner.
7. **Content policy:** Scan in apps/brokers with proper visibility; decide deny/quarantine/approval actions.
8. **Aggregate quotas:** Establish logical + transfer accounting per object, workload, and recipient.
9. **Canary enforcement:** Exercise both legitimate flows and unauthorized paths, checking SLOs and rollback.
10. **Production scale:** Roll out incrementally across namespaces/accounts/regions with log-quality and config-drift alerts.
11. **Audit reconciliation:** Reconcile application decisions, proxy bytes, storage commits, and IAM events.
12. **Operational review:** Govern exceptions, revoke leaked credentials, refresh owners, and run recurring tests.

### 26.3. Verification Criteria Before Declaring "Upload Protected"

An architecture meets the mark when:

- Valid apps reliably **upload exact objects to exact accounts/tenants** within latency/throughput SLOs.
- Wrong workload identity/tenant, disallowed data classes, and out-of-allowlist targets **are denied**.
- **Direct network bypasses, alternate protocols, and IPv6** cannot slip past required policies.
- **Actual streaming/multipart bytes and object commits** are accounted for accurately.
- Policy **failures, unknown classifications, and telemetry gaps** never silently degrade into ALLOW.
- SOC receives **secret-free decision evidence** enabling recipient/owner attribution and incident handling.

### 26.4. Exceptions for Legitimate Large Uploads Need Dedicated Policy

Backups, data migrations, ML artifacts, or incident forensics can legitimately move huge datasets. Instead of disabling quotas globally:

- Grant **temporary exceptions** scoped by workload, source dataset, destination owner, size/time window, and approver.
- Restrict solely to the authorized **object namespace** and operation.
- Document **data classification, encryption/retention/region**, and recipient accountability.
- Use **job-specific quotas** and rate scheduling to protect stability.
- Expire exceptions automatically, retire credentials/URLs, and review object audits afterward.

**Exceptions must solve specific needs rather than creating wildcard uploads** across whole namespaces or cloud providers.

## 27. Common Misconceptions About Upload Limits

| Misconception | Correct Understanding |
|---|---|
| "Upload just means HTTP POSTing a file." | PUT, PATCH, streaming, multipart, JSON, SFTP, and other protocols transmit data too. |
| "HTTPS stops data leaks automatically." | TLS secures transit to a peer without deciding whether that recipient may receive the data. |
| "Blocking port 443 blocks all uploads." | Protocols use other ports; blocking 443 breaks legitimate APIs while leaving other exits open. |
| "Allowing the provider domain means allowing our company bucket." | Cloud providers are multi-tenant; verify exact bucket/account ownership. |
| "Private endpoints mean data never leaves the trust boundary." | Data can still write to foreign accounts/tenants across shared cloud services. |
| "NetworkPolicy reads files and PII." | Standard NetworkPolicy checks network selectors/ports, not content DLP. |
| "Standard Kubernetes NetworkPolicy supports FQDN rules natively." | Domain-based rules require CNI extensions or separate gateways. |
| "Adding a sidecar forces all egress through it." | Capture, `hostNetwork`, exclusions, IPv6, protocols, and CNIs require verification. |
| "Having an egress gateway makes direct egress impossible." | Enforcing routes at CNI/SG/firewalls plus bypass tests remain mandatory. |
| "DNS filtering stops every upload to banned domains." | Direct IPs, caches, DoH/DoT, alternate proxies, and tunnels bypass open routes. |
| "Every HTTPS payload is scanned by the proxy." | CONNECT/TLS passthrough hides request bodies from proxies. |
| "Seeing SNI tells the proxy which bucket is targeted." | SNI proves neither HTTP path, tenant, nor resource owner. |
| "SNI is always plaintext in TLS." | Visibility depends on protocol version, handshake, ECH, inspection, and implementation. |
| "DLP PASS proves data is definitely safe." | Coverage, classifier accuracy, format support, and authorization still bound assurance. |
| "Encrypted files are DLP-scanned just like plaintext." | Without lawful decryption keys, content scanners can turn blind. |
| "Base64/ZIP changes data sensitivity." | Sensitivity remains; detectors may miss data or need bounded safe decoding. |
| "`Content-Length` below cap guarantees a small request." | Chunked/HTTP2 streams or forged headers require counting actual bytes. |
| "One request under 10 MiB means the whole upload is under 10 MiB." | Multipart/resumable workflows span many requests/parts. |
| "One TCP connection equals one object upload." | HTTP/2 multiplexes streams, and connection pools reuse sockets across requests. |
| "One Pod's quota covers the entire service." | Horizontal replicas/regions multiply instances unless accounting is shared. |
| "Failed uploads consume zero bytes." | Bytes may already have been forwarded/received before commit failure; define metrics clearly. |
| "Network egress bytes equal logical object bytes." | Compression, headers, retries, TLS, and server-side copies separate the two numbers. |
| "Small transfers cannot be exfiltration." | A few kilobytes can carry a private key or token. |
| "High byte volume proves exfiltration." | Backups, migrations, and artifact publishing are often legitimately large. |
| "Scanning each multipart part inspects the logical object." | Reassembly, cross-part splits, and full classification can differ. |
| "Scanning File A clears any File B with the same name." | Use immutable versions/hash binding against TOCTOU. |
| "Signed URLs always limit size and allow single use." | Semantics depend on provider/scheme; check expiry, scope, and replay behavior. |
| "A valid signed URL proves business recipient approval." | The URL might still point to an unauthorized bucket/tenant. |
| "Proxy upload blocks also stop cloud server-side copy." | Resource-side API calls move data without crossing workload egress. |
| "NAT public source IP identifies one unique Pod." | Many workloads share NAT IPs; retain time-correlated identity mappings. |
| "Missing proxy logs mean zero uploads happened." | Could reflect bypass, sampling, log outages, or alternate paths. |
| "Flow log ACCEPT means upload succeeded." | Only shows network acceptance at that hop, not committed storage writes. |
| "Storage HTTP 200 means the full multipart upload finished." | May just confirm one part; verify completion/object audit. |
| "A cloud role with `PutObject` satisfies DLP." | IAM governs resource actions, not data content classification. |
| "DLP must read every user secret in raw clear text to work." | Apply data minimization, authorized inspection points, and privacy balance. |
| "If DLP goes down, allow everything for uptime." | Base failure mode on sensitivity; restricted external exports must fail closed. |
| "One false-positive DLP rule justifies turning DLP off." | Use review workflows, test corpora, narrow time-bound exceptions, and owners. |
| "Blocking the suspicious cloud IP solves everything cleanly." | Shared endpoints risk widespread outages; target identities/resources/tenants first. |
| "Logging raw signed URLs aids investigations." | URLs can be bearer credentials; redact secrets and log metadata. |
| "Public source IP in logs authenticates workload identity." | IPs are network metadata, not cryptographic workload identity. |
| "Sharing buckets/roles across Dev and Prod is fine with TLS." | TLS never substitutes for IAM, tenant, or environment isolation. |
| "Updating egress policy protects all Pods/regions immediately." | Verify effective CNI/proxy/firewall state and propagation lag. |
| "Checking IPv4 alone suffices." | IPv6, managed services, and multi-region setups introduce separate paths. |
| "Post-upload scanning stops data reaching external targets." | Once external hosts receive bytes, post-scans aid only detection/response. |
| "No DLP alerts proves data is clean." | Blind spots may stem from pipeline drops, unsupported formats, or false negatives. |

## 28. Review Questions and Design Exercises

1. **What dimensions define workload upload limits?** Identity, data class, recipient, operation, transport, size/rate/time, and approval.
2. **Why isn't a network egress allowlist a complete DLP control?** It misses content, tenant, object ownership, and resource authorization.
3. **Does a cloud object-storage provider IP prove the bucket belongs to the company?** No; providers run shared multi-tenant endpoints.
4. **What does Kubernetes default-deny egress require to take effect?** Enforcing CNI, accurate selectors/ports, and verified non-bypassability.
5. **Does standard Kubernetes NetworkPolicy support FQDN rules?** No; it requires CNI extensions or dedicated egress gateways.
6. **Does an HTTP CONNECT proxy inspect HTTPS PUT bodies by default?** No; plain tunneling leaves payloads encrypted.
7. **Why isn't a valid TLS certificate enough?** Matching peer hostname doesn't verify tenant/account/bucket ownership or authorized data.
8. **Can you stop uploads solely by denying POST?** No; multiple methods and protocols transfer payloads.
9. **Why shouldn't `Content-Length` be the sole byte limit?** Missing/forged headers, chunked transfers, and HTTP/2 streams require counting live wire bytes.
10. **Does a 10 MiB per-request cap stop 100 parts × 9 MiB?** No, not without an aggregate quota.
11. **How do logical bytes differ from transferred bytes?** Compression, headers, TLS, retries, and object overhead separate them.
12. **Does DLP scan PASS imply business-approved export?** No; resource/recipient/tenant approvals remain distinct.
13. **When apps compress/encrypt files before the proxy, how must DLP adapt?** Inspect pre-encryption or deny/review unsupported formats.
14. **Why doesn't allowlisting a storage hostname prevent writes to external buckets?** Multi-tenant hosts serve many accounts; enforce resource-level policies.
15. **Where can signed URLs leak?** Logs/traces/tickets/redirects; treat them as bearer capabilities.
16. **What is the cardinal rule when minting signed URLs?** Derive exact recipient/resource/action/TTL server-side without trusting arbitrary client inputs.
17. **What does an upload broker provide?** Validates source identity, data owner/classification, destination, and quotas prior to transfer.
18. **Why bind hashes/immutable versions after pre-upload scans?** To stop TOCTOU swaps between scanned data and transmitted bytes.
19. **Can `CopyObject`/compose bypass egress quotas?** Yes, by moving data server-side without passing through the workload.
20. **Why aren't flow logs enough to prove exfiltration?** They capture hop metadata/bytes without payload contents, target objects, or business context.
21. **What does storage object auditing clarify?** Attempted calls vs actual committed object versions and requesters where supported.
22. **Why must you avoid summing bytes from both source NIC and NAT?** You risk double-counting the same traffic flow.
23. **Why belong IPv6 and QUIC inside test matrices?** Separate paths/protocols can bypass IPv4/TCP-only controls.
24. **What should happen if the DLP scanner fails during a restricted upload?** Trigger DENY or trusted quarantine per approved failure policy.
25. **Why shouldn't you blindly block all IPs of a SaaS provider upon an alert?** Shared IPs cause collateral outages while missing other endpoints.
26. **Can telemetry leaking a token over an allowlisted endpoint still count as data loss?** Yes; require redaction/token governance beyond network allowlists.
27. **How does a request quota differ from a business job quota?** Request quotas cap single transfers; job quotas cover many parts, requests, and objects.
28. **What evidence proves a deny path truly holds?** Effective CNI/proxy/IAM configs, attempted negative tests, and resource audits.
29. **Why isn't "zero DLP matches" proof of safety?** Coverage gaps, unsupported formats, false negatives, and dropped events undermine confidence.
30. **During post-incident recovery, what ALLOW/DENY checks are mandatory?** Legitimate recipient/data ALLOW alongside unknown owner, Restricted, and direct bypass DENY.

### End-of-Chapter Architecture Design Exercise

A company runs cloud Kubernetes where **`report-writer`** generates customer reports, **`CI runner`** publishes artifacts, **`backup worker`** uploads snapshots to object storage, and **`telemetry agent`** ships metrics/logs to SaaS. Infrastructure spans **service mesh sidecars, egress gateway, NAT, DNS resolver, CNI NetworkPolicy, IAM workload identity, cloud storage API, and a DLP broker**. Some workloads run dual-stack IPv4/IPv6, and ML teams upload large artifacts to a partner.

Produce a design covering:

1. **Data flow diagram** from every workload to each destination, marking all trust boundaries and potential direct egress paths.
2. **Source/destination inventory** detailing workload ID, environment, partner account/tenant, bucket/object prefix, purpose, and data owner.
3. **Data classification matrix** (Public, Internal, Confidential, Restricted), specifying export eligibility and required approvals.
4. **NetworkPolicy/SG/egress gateway policy intent** permitting only exact brokers, DNS, and object APIs with default-deny for unknown and IPv6.
5. **Identity and cloud resource permissions:** dedicated roles/ServiceAccounts, bucket/account/object actions, server-side copy restrictions.
6. **TLS and L7 visibility:** TLS termination points, DLP payload scan locations, CONNECT/passthrough/ECH/QUIC handling.
7. **Multipart/streaming quotas:** per-request, per-object, per-workload/day, per-recipient, concurrency, and retry reconciliation.
8. **Pre-upload scan + integrity binding** for Confidential reports plus quarantine/approval when formats fail scanning.
9. **Signed URL/broker lifecycle:** issuer, recipient, expiry, role scope, log redaction, and revocation.
10. **Safe telemetry:** app/proxy/cloud object audits, sampled flow logs, data minimization, and detection rules.
11. **Four incident hypotheses:** externally owned bucket, multipart quota bypass, telemetry token leakage, IPv6 bypass—listing verification evidence for each.
12. **20-case ALLOW/DENY matrix** plus canary/rollback covering Prod/DR, logical bytes, multipart, and quota/DLP outages.

**Passing criteria:** Architecture proves **legitimate uploads still reach approved services/tenants**, while **wrong identities, disallowed classifications, wrong recipients, quota breaches, or enforcement bypasses** are denied per policy with clean audit trails. Never accept "TCP/443 reachable" as a business-approved upload.

## 29. Upload-Limit Implementation and Operations Checklist

- [ ] Inventoried all **Pods/VMs/functions/CI runners/agents** capable of initiating uploads?
- [ ] Every workload assigned an **owner, environment, business purpose, dedicated identity, and entitlement**?
- [ ] Mapped **data owners, classifications, residency, and recipient approvals**?
- [ ] Clearly separated **egress control, DLP, IAM/resource auth, quotas, and monitoring**?
- [ ] Diagrammed **workload → CNI/SG → proxy/gateway → NAT/firewall → recipient**, including alternate paths?
- [ ] Checked **IPv4/IPv6, `hostNetwork`, service mesh exclusions, managed endpoints, and DR**?
- [ ] Default-deny network egress verified **live at CNI/firewalls**, not just manifests?
- [ ] Verified **DNS/DoH/direct IPs/alternate resolvers/redirects** cannot bypass mandatory egress policy?
- [ ] Service mesh/egress proxy receives intended traffic without **uncontrolled CONNECT/passthrough**?
- [ ] Proxies granted **TLS/L7 visibility** only where policy calls for inspection, never pretending to read ciphertext?
- [ ] TLS inspection meets **privacy, PKI, authorization, and data retention** standards?
- [ ] **TLS peer certificate/hostname verification** remains enforced—never disabled to silence errors?
- [ ] Verified **recipient cloud account/SaaS tenant/bucket/key/prefix**, not just hostname?
- [ ] Cloud IAM/resource policies grant only **necessary upload/write actions**, avoiding broad wildcards?
- [ ] **Server-side copy/replication/compose** governed at the storage resource API?
- [ ] Signed/delegated upload capabilities bind **recipient/action/TTL/owner/approval**?
- [ ] Scrubbed **full signed URLs, Authorization headers, Cookies, private keys, and raw payloads** from logs?
- [ ] Content classification originates from/is checked by **trusted sources**, ignoring self-asserted headers?
- [ ] DLP scanner covers **files, JSON, archives, images, compressed/encrypted formats** per policy?
- [ ] On unsupported formats or DLP timeouts, apply **DENY/REVIEW/trusted quarantine** matched to sensitivity?
- [ ] **Pre-upload scans and actual uploads** bound via object versions/hashes/immutable staging?
- [ ] Defined **per-request, per-part, per-object, per-workload/tenant/day, and per-recipient** limits explicitly?
- [ ] Quotas clarify differences among **logical, transfer, scanned, forwarded, and committed bytes**?
- [ ] Byte counting enforces even without **`Content-Length`, across HTTP/2 streams, and on chunked uploads**?
- [ ] Accounting synchronized **across replicas, regions, retries, resumes, and multipart sessions**?
- [ ] Bounded **concurrent uploads, rates, timeouts, and buffering/decompression storage**?
- [ ] Built **idempotency and cleanup** for failed/aborted uploads and retries?
- [ ] Covered **WebSocket/gRPC/QUIC/raw TCP/SFTP** with protocol-aware controls or explicit denies?
- [ ] Logs capture **source identity, recipient owner, classification, policy revision, request/object ID, and status**?
- [ ] Reconciled **flow logs, proxy bytes, DLP decisions, cloud IAM, and object commits** without double-counting?
- [ ] Logging pipelines monitor **skipped/unsupported/late records, schema drift, and collector failures**?
- [ ] Detection rules incorporate **workload baselines, false-positive handling, and owners**?
- [ ] Investigations separate **potential exfiltration** from **confirmed exposure** using proper evidence?
- [ ] Established **narrow containment, delegated credential revocation, and external recipient deny** playbooks?
- [ ] Protected **forensic evidence, quarantine buckets, access audits, and retention**?
- [ ] Tested **ALLOW approved uploads alongside DENY wrong tenant, data, direct path, oversized, and DLP outage**?
- [ ] Implemented **canaries, business SLIs, change approvals, and safe rollbacks** that never reopen leak paths?
- [ ] Scheduled recurring reviews of **IAM permissions, destinations, cloud account ownership, policy exceptions, and token TTLs**?

**Conclusion:** **Limiting workload uploads** demands far more than a firewall rule or a single MiB limit. An effective policy specifies **which workloads are allowed, what data may leave the boundary, which accounts/tenants/buckets may receive it, which protocols carry it, how total volume is accounted for, and where decisions are enforced**. Combining **default-deny network egress, workload identities, resource-scoped IAM, L7 upload brokers, DLP placed where plaintext exists, cross-multipart/streaming quotas, reconciled telemetry, and incident/revocation procedures** sustains valid workflows while cutting data-loss risk. Only when tests verify both **business-needed ALLOWs and unauthorized DENYs**—including IPv6, cloud APIs, signed URLs, and bypass paths—does an organization hold convincing proof that workload uploads are under control.
