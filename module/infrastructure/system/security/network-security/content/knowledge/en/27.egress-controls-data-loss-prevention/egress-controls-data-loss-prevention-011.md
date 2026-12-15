# Protecting Secrets from Being Transmitted Over the Network

A **secret** is information that an unauthorized person or system can use to authenticate, sign data, access resources, decrypt, or perform privileged actions. Examples include **API keys, bearer tokens, OAuth refresh tokens, private keys, database passwords, session cookies, cloud credentials, webhook signing secrets, and service access keys**. A secret placed into an **HTTP request, DNS query, application log shipped to SaaS, email, message queue, object storage, or unapproved network connection** can cross out of the control boundary even when the request uses HTTPS and returns HTTP 200.

In the **Egress Controls and Data Loss Prevention** chapter of the **SECURITY_NETWORK_SECURITY** module, the goal is not merely **encrypting packets**, but **never sending secrets to parties that do not need to know them, stopping workloads from reaching out-of-scope targets, detecting risky flows, and curbing blast radius when a secret leaks**. This lesson combines **network segmentation, firewalls/egress gateways, VPNs, IDS/IPS, TLS/mTLS, DNS security, cloud networking, Kubernetes NetworkPolicy, secret management, SIEM, and DLP** to build defenses from application code down to networks and operations.

> **Scope and safety:** Every secret, domain name, IP address, event, and request below is **synthetic**, never real credentials. Never send production tokens to live endpoints just to "see if DLP catches them". Test strictly with **synthetic markers** against organization-controlled, authorized sinks. Never capture or decrypt other people's traffic looking for secrets; any TLS inspection or packet capture must follow privacy policies and authorized access scopes.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **secrets, identifiers, PII, credentials, encryption keys, tokens, and other sensitive data**, understanding each category's value, scope, and lifecycle.
2. Diagram secret flows from **secret manager → workload → request/proxy/DNS → destination**, noting trust boundaries where leaks happen.
3. Explain why **TLS/HTTPS/mTLS secures transport without deciding whether a recipient is authorized to receive a secret**.
4. Identify common leak channels through **URL paths/queries, headers, cookies, JSON bodies, redirects, webhooks, tracing, crash reports, telemetry, SaaS, CI/CD, and cloud network egress**.
5. Distinguish **secrets required by legitimate authentication protocols** from secrets sent excessively or to wrong recipients—avoiding naive rules like "block every `Authorization` header".
6. Design **data-flow and destination-identity policies**, spanning app allowlists, destination authorization, egress firewalls, proxies, NetworkPolicies, and IAM.
7. Explain capabilities and limits of **content DLP, secret scanning, entropy/fingerprint detection, TLS inspection, and metadata/flow monitoring**.
8. Build **redaction/sanitization** prior to logging, tracing, error reporting, or third-party integrations, handling encodings/variants without stripping investigation evidence.
9. Plan protections for **Kubernetes Secrets, workload identity, cloud IAM, CI/CD tokens, third-party SDKs, and service meshes**.
10. Execute labs **using zero real secrets** with allow/deny requirements, synthetic event sets, negative tests, and evidence checklists.
11. Handle suspected exposures through **containment, revocation/rotation, usage audits, impact analysis, and postmortems** aligned with risk and owners.

## 2. What Is a Secret and Why Is Network Exposure Special?

### 2.1. Not Every Random-Looking String Is a Secret

| Type | Synthetic Example | What Must Be Protected |
|---|---|---|
| **API key** | `REDACTED_API_KEY` | API permissions, quotas, billing/data access |
| **Access token** | `TEST_TOKEN_NOT_VALID` | Permissions bound by audience, scope, lifetime |
| **Refresh token** | `REDACTED_REFRESH_TOKEN` | Power to mint new access tokens—often even more sensitive |
| **Private key** | `SYNTHETIC_PRIVATE_KEY_PLACEHOLDER` | Principal's signing/decryption/identity authority |
| **Database password** | `REDACTED_DB_PASSWORD` | Account access and database records |
| **Session cookie** | `session=REDACTED` | Active user session, session-hijack risk |
| **Webhook signing secret** | `REDACTED_WEBHOOK_SECRET` | Prevents forged event signatures if leaked |
| **Cloud credential** | `REDACTED_CLOUD_CREDENTIAL` | IAM permissions over cloud resources |
| **Kubernetes ServiceAccount token** | `REDACTED_K8S_TOKEN` | Kubernetes API permissions per RBAC/audience |
| **Encryption/KEK/DEK** | `REDACTED_KEY_MATERIAL` | Confidentiality of encrypted data, key lifecycle |
| **PII** | Name, contact number, address | Sensitive data requiring DLP, though not every PII item is an auth secret |
| **Public certificate/public key** | Public certificate | Not secret by default; the private key must remain secret |

A request UUID, trace ID, or public hash **is not automatically a secret**. Conversely, a short human-readable string can still be a real credential. Detection must factor in **context, format, issuer, data classification, and exploitability**, not length or entropy alone.

### 2.2. Three Properties Driving Severity After a Leak

- **Authority:** a read-only token for one resource differs sharply from an account-wide admin token.
- **Exposure:** an internal log with narrow RBAC differs from third-party telemetry SaaS, public pastes, or external webhooks.
- **Lifetime/revocability:** a short-lived audience-bound token differs from a non-expiring static key; an exposed signing private key may force rotating certificates and trust stores.

**Severity is not measured in bytes leaving the network.** A 40-character API key can cause far worse harm than a massive non-sensitive report.

### 2.3. "Secret Transmitted" Differs from "Secret Used Properly"

Sending a **bearer access token** inside an `Authorization` header to the **exact resource server, verified TLS endpoint, and matching audience/scope** is necessary in many protocols. Defense does **not aim to stop every token from leaving a process**, but to guarantee:

1. Tokens reach **only authorized services**.
2. Tokens **never land in URLs, logs, telemetry, queries, or unintended redirects**.
3. Tokens carry **least privilege**, bounded lifetimes, and cannot be replayed against wrong audiences.
4. Transport authenticates the **exact peer**; apps never disable certificate checks.
5. Secrets can be **revoked and rotated** promptly upon suspected exposure.

Valid requests may traverse gateways/meshes; know **which proxies see tokens**, who can read proxy logs, and which headers get redacted.

### 2.4. Secret Trust Boundaries

~~~mermaid
flowchart LR
  M["Secrets manager / KMS\nrole-scoped access"] --> W["Application workload\nmemory / bounded scope"]
  W --> A["Approved auth endpoint\nTLS + audience checks"]
  W --> L["Logs / traces\nredaction needed"]
  W --> P["Proxy / egress gateway\nallowlist + telemetry"]
  P --> S["Approved external service\ncontract and identity"]
  P -. "Deny unapproved" .-> U["Unknown SaaS / Internet"]
  W -. "Prevent data leak" .-> D["DNS, redirect,\nthird-party SDK"]
  L --> SIEM["Controlled log sink\nRBAC + retention"]
~~~

Valid paths do not mean **every hop gets to view the secret**. In sound designs, credentials travel strictly where the **protocol demands**, while logging/tracing retain metadata or scrubbed traces.

### 2.5. Secrets in Three States

| State | Examples | Primary Controls |
|---|---|---|
| **At rest** | Secret store, etcd, files/volumes, CI variables | Encryption at rest, IAM/RBAC, audit, retention |
| **In use** | Token in process memory, app config | Least privilege, no dumps/logs, bounded lifetime, secret manager |
| **In transit** | HTTP headers/bodies, gRPC metadata, queues, DNS, proxies | Destination validation, TLS/mTLS, egress policy, DLP/redaction |

Encryption **at rest** does not stop a process from reading a secret and shipping it out. Encryption **in transit** does not stop that process from delivering the secret to an untrusted server; both must pair with **destination restrictions and authorization**.

## 3. Threat Model: How Do Secrets Cross Boundaries?

### 3.1. Multiple Leak Points Along One Flow

~~~mermaid
sequenceDiagram
  participant SM as Secret manager
  participant APP as Application
  participant PROXY as Egress proxy / mesh
  participant DNS as DNS resolver
  participant DEST as External destination
  participant OBS as Logs / traces
  SM-->>APP: Short-lived credential
  APP->>DNS: Resolve approved hostname
  DNS-->>APP: Destination address
  APP->>PROXY: Request with scoped auth (if required)
  PROXY->>DEST: TLS connection to verified peer
  DEST-->>APP: Authorized response (via proxy path)
  APP-->>OBS: Status, request ID, redacted metadata
~~~

This represents the **legitimate path**. Risky deviations include putting tokens in URLs so access logs capture them, SDKs shipping diagnostics to vendors, proxies logging `Authorization` headers, clients following cross-origin redirects with credentials attached, code embedding secrets inside DNS queries, or CI jobs uploading raw logs/artifacts out of scope.

### 3.2. Sources of Exposure Are Not Only Attackers

**Leaks from engineering/operational mistakes:**

- Logging raw requests/responses with tokens in debug logs.
- Placing access tokens in query strings for "easy debugging".
- HTTP clients forwarding auth headers across untrusted redirects.
- Telemetry libraries capturing full HTTP headers/bodies by default.
- Diagnostic webhooks or automated incident tickets attaching configs holding secrets.
- CI steps enabling verbose tracing that prints environment variables.

**Leaks from workload compromise or privilege abuse:**

- A process authorized to read credentials sends data to an unapproved endpoint.
- Over-privileged service accounts or node metadata credentials expand blast radius.
- Overly permissive egress on dependencies or agents acts outside expected flows.
- Insiders build connectors/automations pushing sensitive data to personal services.

**Leaks across wrong trust boundaries:**

- Staging services running with production credentials.
- Data planes allowed to reach wrong-owner VPC peers, SaaS tenants, or object stores.
- Proxies/gateways terminating TLS without governing headers/logs.
- DNS, backups, analytics, and APM serving as **network destinations** often omitted from data-flow inventories.

### 3.3. Conditions Required for Harm

An exposure incident often involves:

1. A secret present in a **readable/usable component**.
2. That component producing a **network connection or output artifact**.
3. Egress/routes/gateways **allowing reachability to an unapproved recipient**, or a trusted recipient mishandling/forwarding it.
4. Sensitive data **actually transmitted/written** across the boundary.
5. The token remaining valid or payload content causing harm.

Never declare a secret stolen purely from a `TCP/443 ALLOW` flow. Yet a **live credential spotted inside out-of-scope logs** warrants revocation/rotation even before proof of exploitation emerges.

### 3.4. Is the Payload "Approved Business Data" or a Secret?

A system may export **de-identified analytics reports** to SaaS yet must never embed **production API tokens or private keys** inside those payloads. Therefore egress approval requires:

- **Destination approval:** which domain/endpoint/tenant/account is allowed?
- **Data approval:** which data types and classifications may leave?
- **Purpose and retention:** business need, processing rules, residency, deletion timelines.
- **Credential handling:** which token authenticates the call vs. which tokens **must never appear as outbound data**?

**Network allow never proves data flow legitimacy.** Here is where egress controls meet Data Loss Prevention (DLP).

## 4. Common Network Channels That Leak Secrets

### 4.1. HTTP URL Paths and Query Strings

Placing tokens in URLs exposes them to **proxy access logs, web server logs, browser history, app metrics, cache keys, tracing, CDN analytics, and redirect logs**. Bad patterns:

~~~text
https://api.example.test/v1/export?access_token=REDACTED
https://reports.example.test/credential/REDACTED
~~~

Never treat **TLS** as sufficient protection for secrets in URLs: TLS protects wire transit to the endpoint, yet endpoints, proxies, and telemetry capture decrypted URLs afterward. In browsers, **`Referer`** may disclose URLs or portions depending on `Referrer-Policy` and context; never assume every browser strips queries consistently everywhere.

Countermeasures:

- Use standard API authentication such as **`Authorization` headers** where appropriate.
- **Never put secrets in paths/queries**, even for internal endpoints.
- Strip/redact sensitive parameters across access logs, traces, and analytics.
- Never paste raw credential-bearing URLs into alerts/tickets.
- Enforce appropriate **`Referrer-Policy`** on web apps (while not relying on it alone).
- For presigned URLs, remember they act as **capability tokens** granting access; restrict TTLs, actions, scopes, and scrub raw URLs from logs.

### 4.2. HTTP Headers and Cookies

Headers often carry:

~~~http
GET /v1/account HTTP/1.1
Host: api.example.test
Authorization: Bearer REDACTED_ACCESS_TOKEN
Cookie: session=REDACTED_SESSION
X-Api-Key: REDACTED_API_KEY
~~~

**These structures are illustrative placeholders, not real credentials.** Some secret headers are required by the **exact destination server**, yet teams must avoid:

- Logging all headers by default in edge proxies, service meshes, or middleware.
- Copying headers into error reporting or trace spans.
- Forwarding `Authorization`/`Cookie` to **hosts outside the trust boundary** via redirects or custom HTTP clients.
- Reusing one token across unrelated audiences/tenants.
- Sending an API key header to a partner webhook that doesn't need it.

**Never roll custom "forward all headers" redirect handlers.** Use HTTP clients with origin-bound credential stripping and test behavior in sandboxes. For web cookies, apply **`Secure`, `HttpOnly`, `SameSite`, and narrow `Path`/`Domain`** scopes, remembering server logs can still expose cookies if mishandled.

### 4.3. HTTP Request Bodies, gRPC Metadata, and WebSocket Messages

An API may legitimately take passwords/tokens in an auth endpoint's **request body**. Ensure:

- Secret-bearing bodies go solely to the **exact auth endpoint**.
- Gateways/WAFs/APMs skip logging full bodies unnecessarily.
- Input validation/serialization never echoes credentials back in response DTOs.
- "Dump request on error" middleware **redacts** or disables itself on sensitive endpoints.
- gRPC authentication metadata is protected like HTTP headers and stripped from tracing.
- WebSocket frames can carry tokens in payloads; never assume HTTP handshake logging sees all frames.

**POST is no safer than GET for secrets** if apps log bodies or send them to the wrong target. What decides safety is **data minimization, destination identity, and logging boundaries**.

### 4.4. HTTP Redirects and Cross-Origin Boundaries

An app calls an approved API that returns a 3xx redirect to another hostname:

- Redirect within the same trust domain under the API contract.
- Redirect to an approved CDN/object store for a credential-free download.
- Redirect to an **unapproved host** that must never receive bearer tokens, cookies, or API keys.

Defenses:

1. Allow redirects solely along an **origin/host/scheme allowlist** aligned with purpose.
2. Never forward credentials **cross-origin** absent explicit auth design.
3. Enforce HTTPS and verify hostnames/certificates on every hop.
4. Bound redirect counts and ensure redirects cannot defeat egress policy.
5. Test **3xx** behavior across critical HTTP clients/SDKs.

**HTTP libraries may strip sensitive headers on cross-host redirects**, yet behavior varies by client, version, and custom code—verify rather than assume.

### 4.5. DNS Is a Data Channel Requiring Control

Standard DNS queries transmit **domain names** visible to resolvers, authoritative servers, and DNS telemetry depending on topology. Embedding sensitive strings inside subdomains leaks them across network boundaries.

Risk structure example (synthetic marker only):

~~~text
REDACTED_MARKER.unapproved.example.test
~~~

This illustrates an **indicator to detect**, never instructions to exfiltrate over DNS. Defenses:

- Force workloads onto **managed resolvers**, blocking direct external DNS out of policy.
- Govern both TCP/UDP 53 and **DoT/DoH** per architecture; never assume blocking UDP 53 alone suffices.
- Alert on queries to **novel domains, abnormal label lengths, or unusual cadence** without blindly condemning long CDN/telemetry subdomains.
- Protect DNS logs with scoped access and retention.
- Stop apps from putting API secrets into DNS names, cache keys, or analytics labels at the source.

### 4.6. Log Shipping, Tracing, Metrics, and Crash Reporting

This **frequent network egress path is routinely over-trusted**:

~~~text
Application error
  -> raw exception/request context
  -> APM/OTel collector
  -> SaaS telemetry tenant
  -> long-retention searchable logs
~~~

Secret leak spots:

- Exception messages embedding connection strings.
- HTTP client spans capturing URL queries, `Authorization`/`Cookie`, or bodies.
- Stack traces dumping environment variables or CLI arguments.
- Debug log lines printing full configs.
- Metrics labels storing tokens/session IDs—causing **high-cardinality** issues plus leaks.
- Crash/core dumps exposing process memory.
- Reverse proxy or service mesh access logging capturing raw requests.

**Redact at the source before data enters collectors**, then enforce checks again in pipelines and destinations. Secrets pushed to SaaS logs get indexed and replicated, resisting complete deletion even when UIs mask display values.

### 4.7. Webhooks, Email, Chatbots, and Third-Party SDKs

Treat webhook integrations as **data exports**. Common risks:

- Alert bots posting full environments/configs to chat channels.
- CI bots attaching `.env` files or raw manifests to tickets.
- Payment/analytics SDKs scraping request bodies holding session tokens.
- Support tools uploading diagnostic bundles with private keys.
- Email automation sending active signed URLs to wrong mailing lists.

Controls include **allowlisted recipients/tenants, allowlisted message schemas, data classification, pre-send DLP, connector access controls**, and sample payload audits. A vendor "approved for metrics" is not approved to receive **production API keys**.

### 4.8. Message Queues, Object Storage, and CI Artifacts

Leaks go beyond direct HTTP sockets:

- Publishing secrets to **Kafka/RabbitMQ/SQS-style topics** readable by broad consumers.
- Uploading backups/configs with secrets to external-account object buckets.
- Saving Docker build args, env dumps, Maven/Gradle logs, or CI outputs holding credentials.
- Writing raw Kubernetes Secret manifests into CI artifacts.
- Syncing developer diagnostics to external file shares.

These operations can look **valid at the network layer** while **exposing data to unauthorized recipients**. DLP must cover message brokers/storage plus **resource-level IAM/ACLs**—network firewalls cannot tell whether a bucket, key, or topic belongs to the right recipient.

### 4.9. Non-HTTP Traffic Varies Widely

Non-HTTP protocols follow **distinct payload/metadata paths**; egress audits should inventory DNS, SMTP, SSH, file transfers, UDP/QUIC, syslog, custom TCP, DoH, and service mesh bypasses. Never assume an HTTP proxy sees every payload.

Govern **non-HTTP traffic** via firewalls/CNI ACLs, protocol gateways, hardened configs, and app-layer authorization. Avoid blindly blocking all ICMP/ICMPv6, as **Path MTU Discovery and diagnostics** depend on specific types. Focus on **unapproved data paths**, not just port lists.

## 5. Why Transport Encryption Does Not Stop Exfiltration

### 5.1. What Does TLS Protect?

Configured properly, TLS delivers **confidentiality/integrity between TLS endpoints** and server authentication via certificate validation (mTLS adds client auth). Yet TLS **never checks whether an app should hand a database password to that server**.

~~~mermaid
flowchart LR
  W["Workload holding secret"] --> C{"Recipient\nauthorized?"}
  C -- "Yes" --> TLS["HTTPS/mTLS\nverify peer"]
  TLS --> AP["Approved recipient\nminimal credential"]
  C -- "No" --> DENY["Block pre-transmission\napp policy + egress ACL"]
  C -. "Misconfig" .-> BAD["HTTPS to wrong host\nstill encrypts"]
  BAD --> X["Unauthorized recipient\ngets secret"]
~~~

**An encrypted HTTPS connection to an unauthorized server is a data-policy failure**, not a security success simply because of a browser padlock.

### 5.2. TLS Termination Points Are Trust Boundaries

Requests frequently traverse:

~~~text
App -> Service mesh sidecar -> Egress proxy -> HTTPS destination
~~~

Or:

~~~text
Browser -> CDN/WAF -> API gateway -> application
~~~

Depending on design, TLS is **terminated and re-originated** at one or more proxies. Each termination point can:

- Read plaintext headers/payloads.
- Log/capture content if configured.
- Inject forwarded headers or tracing IDs.
- Apply WAF/DLP/authorization before forwarding.

**mTLS between sidecars does not prevent a token from landing in app or gateway access logs.** Map exact TLS endpoints, key ownership, trust domains, and log viewers.

### 5.3. Never Disable Certificate Verification to "Silence Errors"

If an SDK hits TLS hostname/CA errors reaching a new target, never fix it with **`verify=false`**, skipping hostname checks, or trusting all certs. Proper fix:

1. Verify intended destination, hostname/SAN, and issuer/trust store.
2. Fix certificate chains or DNS/routes.
3. If using corporate inspection proxies, govern **trust roots** and interception scope by policy.
4. Test certificate expiry/rotation and redirects.
5. Never let secrets leave the process toward an unverified peer.

### 5.4. Limits of TLS Inspection/DLP

An enterprise SWG can inspect TLS traffic **when legally authorized and technically viable**. Yet:

- **TLS 1.3, certificate pinning, client mTLS, QUIC/HTTP/3, ECH, and custom protocols** restrict visibility depending on tools/config.
- Inspection adds **trust, key, and privacy risks** and breaks strict pinning apps.
- Egress over **direct VPC routes, NAT, VPNs, or private endpoints** bypasses proxies unless routes force proxy traversal.
- DLP cannot scan plaintext **it cannot see**; metadata detection complements but never equals payload inspection.
- Observing encrypted flows never automatically identifies **tokens inside bodies**; check at the source/app or authorized TLS termination hops.

Never use TLS-cracking tricks to harvest credentials. Aim for **policy at authorized hops, rich telemetry, egress enforcement, and source redaction**.

### 5.5. Valid Encrypted Payloads Can Still Carry Unauthorized Secrets

Sometimes apps ship encrypted archives to external storage. Network DLP sees only **ciphertext**. Prevent leaks with:

- **Data classification** prior to archive creation/export.
- DLP at **application/workload/storage boundaries prior to encryption** where authorized.
- Approvals verifying destination buckets/accounts/tenants, not just hostnames.
- KMS/key release policies and resource IAM.
- Audits covering **archive creation, encryption, upload, and download**.

**Never treat "DLP vs. encryption" as mutually exclusive**: they solve distinct risks at different stages in the data pipeline.

## 6. Designing Trust Boundaries and Egress Policies

### 6.1. Grouping Destinations

| Destination Class | Examples | Policy |
|---|---|---|
| **Approved auth server** | Identity provider token endpoint | Narrow scope, TLS validation, audience-bound creds |
| **Approved resource API** | Business API consuming tokens | Exact principal/token and endpoint only |
| **Internal secrets manager** | Vault / cloud secret manager / private endpoint | Least-privilege IAM, TLS/mTLS, audit |
| **Central observability** | OTel/APM/log collector | Metadata/redacted fields only; retention/RBAC |
| **Approved vendor/SaaS** | Specific payments/analytics/CRM tenant | Data contract, tenant-bound access, DLP |
| **Internal broker/storage** | Queue/topic/bucket/project | Resource-level policy and classification |
| **Unapproved Internet** | Unreviewed hosts | Default deny or time-bound approval |
| **Unapproved private peer** | VPC peering, partner VPN, shadow endpoints | Never trust private IPs automatically |
| **Node/metadata/control plane** | Cloud metadata, node services | Block ordinary workloads outside clear needs |

Destination inventories must track **hostname/identity, IP ranges where relevant, protocol/port, allowed principals, permitted data tiers, owner, business justification, expiry, and audit sink**.

### 6.2. Need-Based Egress Allowlists

Principles:

1. **Default-deny egress** in sensitive tiers; allow verified dependencies explicitly.
2. Allow **exact hostnames/service identities/resources** where supported, avoiding broad CIDRs.
3. Pair **L3/L4 firewalls/NetworkPolicy** with **L7 gateway policies**.
4. Send **audience-matched secrets** solely to exact endpoints; block cross-origin redirect leaks.
5. Where SaaS uses CDNs/shared IPs, never rely purely on IP allowlists as tenant authorization.
6. Account for IPv4/IPv6 and non-HTTP protocols.
7. When mandating egress proxies, **block direct bypass paths** at CNI/cloud firewalls.
8. Track policy drift, exception expirations, and negative test results.

One IP serves many hosts/tenants; one FQDN changes IPs over time. **No single destination attribute suffices for both routing and data authorization.**

### 6.3. Separating Three Decisions

~~~text
Decision A — Network reachability:
  Is workload W allowed to connect to destination D:port?

Decision B — Recipient and transport:
  Is D the verified TLS peer / service / account/tenant intended?

Decision C — Data authorization:
  Is secret S allowed to be disclosed to D for purpose P?
~~~

If A and B pass while C fails, **block or scrub the secret from the payload**. Conversely, an API needing valid auth fails if A blocks all outbound traffic—open minimal verified paths matching the API contract.

### 6.4. Control Order and Risk of False Assurance

**Egress proxy DLP** does nothing if traffic bypasses the proxy via Node NAT or VPC peering. Pod **NetworkPolicy** verifies neither **TLS certificates/audiences**, and even a read-only token leaks intelligence if sent to an untrusted host.

Enforce **multi-point controls**:

~~~mermaid
flowchart LR
  A["App outbound request"] --> V["Schema validation\nredaction, allowlist"]
  V --> NP["CNI NetworkPolicy\nor host firewall"]
  NP --> GW["Egress gateway/SWG\nTLS identity + DLP"]
  GW --> C["Cloud route/firewall\nblock direct bypass"]
  C --> D["Approved recipient\nIAM/resource policy"]
  OBS["Proxy/CNI/app/cloud audit"] -. "Correlate" .-> V
  OBS -. "Correlate" .-> GW
  OBS -. "Correlate" .-> D
~~~

This illustrates **decision layers**, not fixed wire ordering: CNIs may enforce NetworkPolicy pre- or post-NAT, and apps may address gateways explicitly. Always check **effective routes**, not just architecture slides.

## 7. Reducing Secret Movement via Identity and Lifecycle Governance

### 7.1. A Secret Absent Cannot Be Sent Accidentally

This is **data minimization**: shrink secret copies and scope before relying on DLP. Prefer:

- **Workload identity/federation** over static long-lived cloud keys where supported.
- **Short-lived, audience-bound, purpose-bound access tokens** with minimal scopes.
- Never copying production secrets to staging/dev.
- Never embedding secrets in source code, Dockerfile layers, build args, Git history, or CI artifacts.
- Issuing credentials solely to **containers needing them**, not every sidecar/container on a Pod/host.
- Keeping master secrets/private keys server-side via **server-to-server exchanges** instead of shipping them to clients.
- Using **credential-holding brokers/proxies** where appropriate so individual Pods never hold raw secrets.
- Minimizing components that log raw headers/bodies.

**DLP is a last safety net for mistakes**, never an excuse to hand out overbroad secrets and inspect every request afterward.

### 7.2. Secret Managers, KMS, and Application Code

Pattern:

~~~mermaid
sequenceDiagram
  participant ID as Workload identity provider
  participant APP as App workload
  participant SM as Secret manager
  participant API as Approved service
  APP->>ID: Authenticate workload identity
  ID-->>APP: Short-lived scoped assertion
  APP->>SM: Authorized secret request over TLS
  SM-->>APP: Scoped credential / reference
  APP->>API: Only required credential for intended audience
  API-->>APP: Authorized result
  APP->>APP: Discard/rotate local credential on schedule
~~~

Control checkpoints:

1. **Who can read which secrets?** Scope IAM/RBAC by workload, namespace, environment, and purpose.
2. **What are token scopes, audiences, and lifetimes?** Never give admin creds to read-only tasks.
3. **Where are secrets cached?** Keep out of disks, logs, and core dumps; honor TTLs.
4. **Can they rotate and revoke cleanly?** Eliminate static keys where safer alternatives exist.
5. **Are accesses and usage audited?** Know exactly what must rotate upon exposure.
6. **Is peer identity verified** when connecting to the secret manager?

**KMS systems** typically expose encrypt/decrypt or unwrap APIs rather than exporting raw root keys. Whenever architectures can use **key references or remote crypto ops**, avoid exporting raw private keys/KEKs to applications.

### 7.3. Kubernetes Secrets Are Not a Complete Security Boundary

Kubernetes `Secret` manifests/API values are base64-encoded. **Base64 is not encryption.** Strengthen them by:

- Restricting **RBAC `get`/`list`/`watch` on Secrets**, since `list`/`watch` exposes payloads too.
- Enabling **encryption at rest** for control-plane/etcd data stores where supported.
- Using external secret stores/CSI drivers/operators under strict sync permissions.
- Mounting **only required secrets**; adopt workload identity/direct federation to cut static copies.
- Never dumping `kubectl get secrets` into CI logs or tickets.
- Restricting debug/ephemeral containers and privileged host access to volumes/processes.
- Checking projected token expiry, audience, and bound-token behavior instead of assuming static eternal ServiceAccount tokens.
- Blocking Kubernetes API tokens from leaking over egress/metadata paths; audit node/cloud IAM.

**Even with Secrets encrypted at rest, apps decrypt them in use and can leak them over outbound requests.** App redaction and egress controls remain mandatory.

### 7.4. Env Vars, Mounted Files, and CLI Arguments

Placing secrets in **environment variables** is convenient yet risks exposure via debug dumps, crash reports, child processes, or `/proc` visibility depending on OS/container setup. Mounted files support cleaner rotation on some platforms yet carry **filesystem access, backup, and logging** risks.

No single delivery method fits every app. Compare:

| Mechanism | Strengths | What Must Be Governed |
|---|---|---|
| Env vars | Easy integration, ubiquitous | Logs/dumps, process access, restart/rotation |
| Mounted secret files | Filesystem permissions, clean references | File access, backups, rotation reload |
| Runtime secret API | On-demand, audited, scoped | Network identity, retries, cache/lifetime |
| Workload identity/federation | Cuts static keys, short-lived tokens | Trust config, audience/scope, metadata endpoints |
| KMS ops / key references | Avoids exporting raw key bytes | IAM, operation scopes, data policy |

**Never dump full environments to debug a network issue.** Log scrubbed status codes and safe identifiers instead.

### 7.5. Benefits and Limits of Secret Rotation

Rotation shrinks **exploitation windows**, yet cannot erase copies already sitting in logs/backups; multi-system shared secrets also risk downtime during swaps. Workflow:

1. Identify owner, issuer, consumers, and environments.
2. Provision replacement credential with least privilege.
3. Roll out with **safe overlap periods** where provider-supported.
4. Confirm all legitimate clients switched over.
5. **Revoke** the old credential—don't merely hide values in a UI.
6. Monitor connection failures/audits for lingering consumers.
7. Handle log/artifact retention per data governance.

For short-lived tokens, instant **revocation** isn't always supported—know lifetimes, audiences, and compensating controls. Exposed **signing private keys/certs** require rotating certificates, trust anchors, and checking signed artifacts.

### 7.6. Machine-to-Machine Authentication Must Bind Target Audiences

Service S using a token issued for API-A to call API-B violates **credential audience boundaries**. Valid TLS to B does not make disclosing A's token acceptable.

Minimum binding:

~~~text
Credential:
  issuer       = approved identity provider
  audience     = API-A only
  permissions  = report:read
  lifetime     = short, rotated

Destination:
  scheme       = https
  host         = api-a.example.test
  TLS peer     = validated
  owner        = approved integration team
  allowed data = report query + audience-bound token
~~~

**Never forward that token to APM/trace/error exporters.** Loggers should emit only API name, request ID, response category, and sanitized principal references.

## 8. Redaction and Data Controls Before Sending

### 8.1. Source Redaction Is the Strongest Boundary for Telemetry

Loggers/collectors should enforce an **allowlist of loggable fields** instead of dumping full requests by default. Whenever request details are genuinely needed:

- Strip/mask **`Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key`, `Proxy-Authorization`**, and custom auth headers.
- Scrub query params such as **`token`, `key`, `credential`, `password`, `secret`, `signature`, `code`** semantically, not only by exact string match.
- Replace credential fields inside JSON/bodies or gRPC metadata with **`[REDACTED]`**.
- Keep secrets out of exception messages and metric labels.
- Never log private keys, session cookies, refresh tokens, or raw cloud credentials—even if APM sampling drops to low rates.
- Validate with synthetic test markers proving **every collection hop** strips them cleanly.

**UI dashboard masking is insufficient** once raw secrets reside in collectors, object stores, or SaaS indexes. Redact **prior to storage or egress**.

### 8.2. Allowlist Schemas Beat Pure Blacklists

Safe event example:

~~~json
{
  "event_type": "external_api_call",
  "workload": "orders-api",
  "destination": "api-a.example.test",
  "method": "POST",
  "route_template": "/v1/orders/{id}",
  "http_status": 200,
  "duration_ms": 37,
  "authenticated_principal_ref": "service-account:orders-api",
  "request_id": "req-synthetic-001",
  "secret_fields": "omitted"
}
~~~

Avoid logging:

~~~json
{
  "url": "https://api-a.example.test/v1/orders?id=123&access_token=REDACTED",
  "headers": {
    "Authorization": "Bearer REDACTED",
    "Cookie": "session=REDACTED"
  },
  "payload": "RAW_BODY_MAY_CONTAIN_SECRET"
}
~~~

Even with **placeholders** in the second example, dumping raw URLs, headers, and bodies remains unsafe whenever real credentials flow through.

### 8.3. Schema-Driven Redaction Workflow

~~~text
function safeTelemetry(event):
    safe = {
      "timestamp": event.timestamp,
      "workload": sanitizeIdentifier(event.workload),
      "method": event.http.method,
      "route_template": getApprovedRouteTemplate(event.http.path),
      "status": event.http.status,
      "request_id": validateSafeRequestId(event.request_id)
    }

    # Never append raw URL, raw headers, cookies, body or env.
    # For exceptional debug fields: classify then redact before export.
    if hasApprovedDebugException(event):
        safe["diagnostic_code"] = approvedErrorCategory(event.error)

    return safe
~~~

This pseudocode **collects only essential fields** rather than trying to magically parse arbitrary schemas. Keep sensitive object IDs out of route templates unless authorized, and remember user/tenant IDs can also carry privacy requirements.

### 8.4. Why Regex and Partial Masking Fall Short

Gaps include:

- Secrets **lacking fixed prefixes** or base64 blobs resembling normal strings.
- Regex missing **encoded, split, multiline, nested JSON/XML, or binary payloads**.
- Fields named `password` occasionally holding benign placeholders, while secrets hide in harmlessly named fields.
- Partial head/tail masking exposing enough characters on short or predictable tokens.
- Log processors scrubbing one field while **raw request bodies or stack traces** retain copies.
- Plain unsalted hashes of low-entropy passwords enabling offline brute-forcing if shared widely.

Prioritize **non-collection**, then **schema-based redaction**, then **pattern/context DLP** as a secondary guard. Never treat regex as an airtight guarantee.

### 8.5. Handling Secrets Already Exposed in Logs

If a secret enters loggers:

1. **Stop copying** the raw secret into tickets, alerts, or emails.
2. Map log sink access controls, replication, and exports.
3. Revoke/rotate the credential with the owner per severity priority.
4. Close the leak path and verify pipelines now scrub cleanly.
5. Execute **secure deletion/retention purges** where supported and mandated by policy.
6. Audit credential usage across the exposure window.
7. Retain only minimal fingerprints/evidence under tight access controls.

**Deleting a line in a UI dashboard does not prove backups, search indexes, and snapshots are clean.** Verify deletion semantics with owners, vendors, and retention rules.

### 8.6. Canary Markers Enable Testing Without Real Secrets

Define a clearly non-functional synthetic marker, e.g.:

~~~text
TRAINING_SECRET_MARKER_2026_001_NOT_A_CREDENTIAL
~~~

This string **is rejected for authentication everywhere**; it serves purely as a **test canary**. Use it in sandboxes to check:

- Do unauthorized requests get blocked prior to egress?
- Do loggers scrub the marker before emission?
- Does DLP alert accurately when inspecting marker-laden payloads?
- Do collector alerts report **location and class** without copying raw payloads?
- Does valid marker-free traffic keep flowing smoothly?

Never take a live secret and tack `_TRAINING` onto it to test—it remains an active credential and still leaks if mishandled.

## 9. DLP: Detecting and Blocking Secrets in Data Flows

### 9.1. Where Can DLP Inspect Traffic?

**Data Loss Prevention** spans classification, detection, monitoring, and blocking sensitive data leaving toward unauthorized targets. Deployment points:

- **Source/application:** inspect payloads prior to serialization or HTTP client/SDK calls.
- **Endpoint/agent:** monitor apps, clipboards/uploads, or process egress per OS permissions.
- **Network egress gateway/SWG:** inspect traversing flows, optionally with authorized TLS decryption.
- **API gateway/Service mesh proxy:** inspect requests/responses where proxies terminate plaintext cleanly.
- **Storage/SaaS CASB/API scanning:** inspect uploaded objects or SaaS configs per API scope.
- **CI/CD pipelines:** scan configs, artifacts, and build logs **prior to publishing**.
- **Log/telemetry pipelines:** scrub or block sensitive strings ahead of external collectors.

No single point covers everything. **End-to-end TLS, direct bypasses, non-HTTP protocols, and binary/encoded formats** create blind spots for network gateways.

### 9.2. Detection Methods

| Method | Valid Example | Strengths | Limitations |
|---|---|---|---|
| **Exact match / fingerprint** | Matching registered markers | High precision for known secrets | Blind to unregistered/new secrets |
| **Structured pattern** | Organization-issued credential format | Easy to deploy | False positives/negatives across variants |
| **Entropy + context** | Random strings near `token` fields | Catches unknown formats | Random IDs/hashes spark false positives |
| **Field/name classification** | `Authorization`, `password`, `private_key` | Clear semantics | Misses secrets inside oddly named fields |
| **Data classification/tagging** | Restricted-labeled objects/columns | Fits governance | Relies on accurate tag propagation |
| **ML/classifiers** | Spotting unusual token context | Broad pattern coverage | Tuning/explainability/privacy challenges |
| **Behavioral/network anomalies** | Novel host/rare port/egress spike | Works without plaintext | Cannot confirm payloads hold secrets |
| **Resource-level audits** | IAM secret read followed by object upload | Correlates actions/intent | Does not verify exact object payload |

**Never block production traffic purely on entropy thresholds**: hashes, compressed files, UUIDs, and ciphertext all score high entropy. Combine **destination, owner, classification, known patterns, and timing**.

### 9.3. Exact Secret Detection Without Leaking Raw Secrets to SIEM

Organizations can maintain an **authorized fingerprint inventory** under strict access locks. When matching exact secret values:

- Hash canonicalized secrets using **HMAC with centrally managed secret keys** instead of shipping raw secrets or unsalted hashes into broad analytics.
- Run matching inside a **trusted detector component**; never distribute HMAC keys or fingerprint tables broadly.
- Alerts record **secret class, fingerprint reference, owner, destination, and decision**—never the literal secret.
- Guard short/low-entropy secrets against offline guessing by tightly limiting detector access.
- Define **canonicalization** rules clearly (trimming, encoding, case sensitivity, bounded Unicode/URL decoding) to avoid mangling inputs.
- Version fingerprints across rotations and purge retired entries.

**No HMAC eliminates the need to lock down the detector itself**: any component seeing both raw payloads and known fingerprints requires tier-1 security controls.

### 9.4. Confidence-Driven Policies

Sample policy table:

| Signal | Destination | Action | Rationale |
|---|---|---|---|
| Known private-key material | Any unapproved external SaaS | **Block + incident** | Extreme sensitivity |
| Known prod API token | Token's authorized resource server | **Scoped allow + no raw logging** | Legitimate protocol use |
| Known prod token | Analytics/telemetry vendor | **Block + incident** | Wrong recipient |
| Synthetic canary marker | Training sink | **Detect only / test** | Non-functional test string |
| Unknown high-entropy string | Approved API matching business schema | **Inspect / contextual review** | Likely valid correlation ID |
| Unknown high-entropy string | Unknown external endpoint | **Risk score + restrict** | Elevated destination/data risk |
| Clean debug plaintext | Controlled internal collector | **Allow + retention** | Valid telemetry |
| Employee PII | Uncontracted vendor | **Block / review** | DLP governance |

This is an **illustrative table**. Never turn on production blocks from untested detectors; obtain data-owner/security sign-off, test false positives, and keep rollbacks ready.

### 9.5. DLP Verdicts Must Record Appropriate Evidence

Safe synthetic event:

~~~json
{
  "event_id": "dlp-synthetic-001",
  "event_time": "2026-11-28T06:10:00Z",
  "workload": "orders-api",
  "principal": "sa:orders-api",
  "destination_host": "unapproved.example.test",
  "destination_class": "unapproved_external",
  "data_class": "credential_marker",
  "match_type": "synthetic_canary",
  "fingerprint_ref": "training-marker-001",
  "action": "block",
  "raw_payload_in_event": false,
  "policy_version": "egress-policy-v3",
  "synthetic": true
}
~~~

**Never log** full request bodies, bearer tokens, or TLS private keys "for better evidence". Incident forensics may store restricted authorized artifacts separately, while routine alerts carry only **references, safe hashes/fingerprints, and context**.

### 9.6. Unit of Enforcement: Request, Connection, or Export Job?

Placing DLP at different tiers yields different outcomes:

- **Application check:** blocks request creation or strips forbidden fields.
- **HTTP proxy:** blocks inspected requests/uploads inline; requires sound streaming limits.
- **TCP firewall/NetworkPolicy:** blocks connections by IP/port without **content analysis**.
- **SaaS/API scan:** catches violations **post-upload**, triggering quarantine/delete/revoke rather than pre-exit blocking.
- **CI secret scanner:** stops code/artifacts before publishing without replacing runtime egress controls.

Distinguish **prevention, detection, and post-exposure remediation** accurately. A post-upload CASB scan **must never be reported as blocking a secret before it left the cluster**.

### 9.7. False Positives, False Negatives, and Exceptions

Common false positives:

- Random request IDs or checksums resembling tokens.
- Test fixtures carrying mock values.
- Base64-encoded small images/blobs.
- Example JWT strings inside documentation.
- Valid auth headers sent to authorized resource servers.

Common false negatives:

- Custom proprietary secret formats.
- Encrypted/binary/unparsed payloads.
- Redirects or direct egress bypassing DLP gateways.
- Secrets split, transformed, or buried in nested archives.
- Outdated regexes after providers change token prefixes.

Tuning process:

1. Validate against a **synthetic corpus** spanning positive, negative, and edge cases.
2. Measure precision/recall on **authorized samples** without harvesting raw production secrets for training.
3. Add context: field names, principal, recipient, endpoint, policy owner.
4. Run **detect-only** evaluation periods with explicit risk acceptance.
5. Enable blocking on high-confidence classes/matches post-review.
6. Provide an SLA-backed false-positive resolution workflow with **exception expirations**.
7. Feed post-incident gaps back into detector rules and regression checks.

**Never let one person grant permanent global DLP bypasses for all destinations.** Scope exceptions tightly by workload, purpose, data class, target, expiry, and approver.

### 9.8. TLS Inspection Does Not Equal "Reading Every Secret"

Even with authorized HTTPS decryption, proxies still fail on **compressed, multipart, protobuf, inner-encrypted bodies, nested zips, or proprietary encodings**. Safeguards:

- Bound parser depth, sizes, and decompression ratios against DoS.
- Handle data formats safely across streaming/large payloads.
- Inspect solely under clear legal/privacy authorization.
- Define explicit **fail-open/fail-closed** rules for timeouts or unsupported formats.
- Shift high-risk protections to **source-level checks** wherever network inspection turns blind.
- Report unparsed/unsupported ratios honestly instead of claiming "100% scanned".

### 9.9. Precise DLP Aligns with Business Intent

A payment integration must transmit a **provider-scoped payment token**, never the company's **private signing key**. A support ticket needs a request ID, never a session cookie. Therefore **contextual data allowlists** work far better than crude bans on "every token-looking string".

## 10. Multi-Layer Egress Control Architecture

### 10.1. Application-Layer Controls

**Primary layer:**

- HTTP client wrappers validating **approved hosts, schemes, ports, and redirect chains**.
- Strict payload schema allowlists per integration.
- Never attaching global `Authorization` headers across all client instances.
- Injecting secrets via **destination-bound credential providers**.
- Rate limits and export approvals for bulk transfers.
- App audits recording who exported what and when, omitting raw secrets.

**Never validate destinations via string-prefix URL checks.** Parse and canonicalize hostnames safely, addressing DNS resolution, redirects, and proxy settings. Sensitive backends should select from **registered destination IDs** rather than accepting arbitrary user-supplied URLs.

### 10.2. Container/Host-Layer Controls

- Least-privilege processes lacking unneeded network/firewall admin capabilities.
- Container/Pod egress policies defaulting to deny on sensitive tiers.
- Pod Security/admission blocking unapproved **`hostNetwork`, privileged capabilities, and secondary NICs**.
- Blocking direct calls to node/cloud metadata credential endpoints outside explicit needs.
- Tracking eBPF/CNI/host flows by Pod UID and workload identity where supported.
- Protecting runtime secret access across `/proc`, volumes, process dumps, and debug ports.

### 10.3. Network/Cloud Boundary Controls

- VPC/subnet routing, cloud SGs/NACLs/firewalls, and NAT/egress gateways.
- Managed DNS resolver enforcement, DNS security, private DNS rules, and DoH/DoT controls.
- Private service endpoints scoped to exact **resources, accounts, and tenants** per provider capability.
- Network segmentation isolating production from partner/dev SaaS links.
- Restricting VPC peering/VPN/on-prem routes using prefix allowlists.
- Proxy/SWG verification of TLS hostnames, recipients, and authorized payload DLP.
- Monitoring alternate paths for bypass attempts.

### 10.4. Destination Resource Controls

A connection reaching an approved storage host yet writing to the **wrong bucket/tenant** still leaks data. Enforce:

- Resource policies and IAM scoped to exact buckets, objects, prefixes, queues, or topics.
- Data classification tags and approved sharing scopes.
- Per-account/tenant destination validation.
- Object write audits and retention/quarantine policies.
- Scoped authentication/certificates with revocation.

### 10.5. Egress Gateways vs. Bypass Paths

~~~mermaid
flowchart TB
  W["Workload with limited secret"] --> CNI["Pod egress ACL"]
  CNI --> P["Approved egress proxy / SWG"]
  P --> V["Verify TLS peer and destination"]
  V --> DLP["DLP on inspectable allowed content"]
  DLP --> DEST["Approved API/tenant"]
  CNI -. "Attempt direct path" .-> NAT["Node NAT / VPC peering"]
  NAT -. "Deny by cloud firewall" .-> BLOCK["Unauthorized destination"]
  AUD["App / CNI / proxy / resource audit"] -. "evidence" .-> P
  AUD -. "evidence" .-> NAT
~~~

An egress gateway governs **only traffic passing through it**. Blocking direct exits demands **underlying network enforcement**. Never assume service mesh egress configs automatically turn VPC routing into an unbypassable firewall.

### 10.6. Evaluating Paths Outside HTTP Proxies

| Path | Visible to HTTP Proxy? | Compensating Controls |
|---|---|---|
| Direct UDP DNS/DoT/DoH | Depends on proxy/route/protocol | DNS governance + firewall |
| UDP/QUIC/HTTP3 | Not by default on TCP HTTP proxies | Protocol policy, gateway support |
| Private VPC peering | Can bypass public egress proxies | VPC routes/firewalls, app IAM |
| On-prem VPN/private circuit | Direct private path possible | Prefix ACLs, source DLP, resource auth |
| Secondary CNI interface | Mesh/CNI-dependent | Per-interface rules, admission |
| `hostNetwork`/NodePort | Dataplane-dependent | Host firewalls, cloud SGs, audits |
| Object storage via private endpoint | Often bypasses SWG | Endpoint resource policies, classification |
| Embedded app SaaS SDKs | Only if traffic hits enforced proxy | SDK governance, payload allowlists |
| Message broker publishes | L4 gateways miss message semantics | Topic ACLs, producer schema/DLP |
| Log/telemetry exporters | Often service-specific paths | Source + collector redaction |

Test **source IP/identity, destination, protocol, path, IPv4/IPv6, NAT state, and final resource permissions**—not merely whether one firewall rule exists.

### 10.7. Fail-Safe Behavior for Egress DLP

When DLP engines or proxies fail:

- For **high-risk targets/secrets**, enforce **fail-closed** rules on sensitive exports.
- For low-sensitivity telemetry, consider **bounded local buffering** or graceful degradation to preserve availability.
- **Never fail over to direct Internet** when policy mandates proxies; fallbacks require equivalent security controls and prior approval.
- Alert on proxy/DLP health and latency, logging visibility gaps.
- Deploy canaries, bounded queues/timeouts, and recovery runbooks.

No universal fail-closed setting fits every workload without weighing SLOs, availability, and privacy. **Classify data paths**, document tradeoffs, and test failure modes.

## 11. Kubernetes, Cloud, Service Mesh, and CI/CD: Controlling Secret Sources

### 11.1. Multiple Paths Feed Secrets Into Kubernetes Pods

Typical credential flows:

~~~text
Kubernetes Secret / external secret provider
  -> mounted volume or controlled environment/config
  -> application process
  -> HTTP client / SDK / database driver
  -> CNI / proxy / gateway / VPC route
  -> intended destination OR unintended destination
~~~

Even under a restrictive NetworkPolicy, a Pod can leak a secret to an **allowed target** for the wrong purpose—such as slipping a database password into analytics payloads. Pair:

- **Secret access policy:** which Pods may read which secrets.
- **Data schema policy:** which fields each integration may emit.
- **NetworkPolicy/egress gateway:** where Pods may connect.
- **Workload identity/TLS:** authenticates recipients and access rights.
- **DLP/app audits:** verifies data stays within purpose.

### 11.2. Default-Deny Egress Template for an App Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-deny-egress
  namespace: secret-egress-lab
spec:
  podSelector:
    matchLabels:
      app: test-client
  policyTypes:
    - Egress
~~~

This example is for a **lab namespace**, not blind production copy-paste. Once CNI enforces NetworkPolicy, matching Pods become **egress-isolated**, requiring explicit allow rules for valid dependencies. **If another policy grants broader egress**, rules additively combine, keeping that broad allow active.

Never treat NetworkPolicy as a **content-aware DLP engine**: it ignores HTTP headers and payloads, solely blocking unauthorized network targets.

### 11.3. Template Allowing Egress to a Designated Pod

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-allow-approved-sink
  namespace: secret-egress-lab
spec:
  podSelector:
    matchLabels:
      app: test-client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: approved-sink
      ports:
        - protocol: TCP
          port: 8080
~~~

Within the same namespace, an egress `podSelector` matches **target Pods**, not Services. Calling via Service ClusterIP on targetPort 8080 involves CNI-specific NAT/translation enforcement order—test **both Service VIP and direct Pod IP paths**.

**Labeling a Pod `approved-sink` does not grant it rights to production secrets.** This purely opens lab reachability. Prevent label spoofing via RBAC/admission controls and rely on **recipient identity + application authorization**.

### 11.4. DNS Egress Under Default-Deny

Apps resolving hostnames need explicit resolver paths. Typical CoreDNS example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-allow-cluster-dns
  namespace: secret-egress-lab
spec:
  podSelector:
    matchLabels:
      app: test-client
  policyTypes:
    - Egress
  egress:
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

**Not universally portable:** CoreDNS labels, NodeLocal DNSCache, resolver IPs, CNI rule order, and DNS proxies differ per cluster. Verify **real cluster DNS endpoints**. Misconfigured DNS allows cause outages—never fix broken DNS by opening all outbound traffic.

### 11.5. Secrets, ServiceAccounts, and Node Metadata

Kubernetes ServiceAccount tokens and cloud identities demand:

- **Audience and lifetime scoping** so tokens cannot replay across unintended services.
- Least-privilege Kubernetes API RBAC.
- Cloud workload identity instead of static cloud access keys.
- Node metadata/credential endpoint protections per provider architecture—never assume Pod NetworkPolicy alone blocks all host-mediated metadata access.
- Tight limits on privileged/`hostNetwork` Pods and secondary interfaces.
- Audits of token/secret issuance and unusual cloud API calls.

Set **`automountServiceAccountToken: false`** on Pods not calling the Kubernetes API safely. When Pods truly need tokens, scope them narrowly instead of dropping in static `cluster-admin` credentials.

### 11.6. CI/CD Secrets and Network Egress

Build runners hold secrets, registry tokens, and cloud roles. Risks:

- Printing `env` or verbose shell traces (`set -x`).
- Baking secrets into Docker layers, artifacts, or test reports.
- Uploading logs/artifacts to **out-of-scope buckets/tenants**.
- Third-party CI actions/dependencies inheriting broad repo/network access.
- Untrusted pull requests executing with production secrets.
- Docker build args leaking credentials into image metadata/history depending on tooling.

Controls:

1. Issue secrets **strictly to trusted jobs, branches, and protected environments**.
2. Use **OIDC federation/ephemeral credentials** with tight scopes.
3. Pin, review, and sandbox third-party actions and dependencies.
4. Isolate untrusted fork PRs completely from production secrets.
5. Separate build roles from publish/deploy roles.
6. Scan **source, build logs, artifacts, and container images** pre-publish.
7. Restrict **runner network egress** and permitted registries.
8. Protect logs and auto-**revoke/rotate** whenever real credentials leak in pipelines.

### 11.7. Egress from Dependencies and Third-Party SDKs

Libraries/SDKs frequently phone home for:

- Crash diagnostics and analytics.
- License/feature checks.
- Version/update checks.
- Support telemetry.
- Remote feature flags/configs.

Dependency governance must verify **network destinations, payloads/headers, opt-in/opt-out flags, retention, data residency/tenants, and change control**. **SCA/SBOMs** inventory packages yet **never prove runtime network targets or payloads**—pair them with runtime telemetry and egress policy.

### 11.8. Cloud Private Endpoints Still Require Resource Controls

Private endpoints to object stores or secret managers **narrow network paths**, yet still require verifying:

- Destination cloud account/project/subscription and resource IDs.
- Resource policies (buckets, containers, topics, secrets).
- Workload IAM role and request conditions.
- TLS peer identity and endpoint DNS mapping.
- VPC endpoint policies where supported.
- Source and destination flow/audit logs.

**Shared cloud service hostnames or private endpoints never grant implicit safety across external buckets/tenants.** Uploading to an external-account bucket over a private backbone still breaks egress policy.

### 11.9. Service Mesh Sidecars and Egress Gateways

Sidecars manage TLS origination, mTLS identity, routing, and metrics—yet **not every Pod, port, interface, or protocol necessarily traverses the sidecar**. Check:

- Uninjected Pods or partial mesh migrations.
- `hostNetwork` or secondary interfaces.
- Port/IP exclusions and iptables/eBPF redirect gaps.
- UDP/QUIC/DNS traffic bypassing TCP HTTP capture.
- VPC NAT/peering routes skipping egress gateways.
- L7 proxies inspecting only opaque TLS metadata without HTTP decryption.

**A running sidecar does not prove DLP enforcement**, and **mTLS does not keep secrets inside trusted audiences**. Combine NetworkPolicy/cloud firewalls with app-layer payload checks.

### 11.10. Egress Over Hybrid VPNs and Partner Circuits

A Pod reaching on-prem services travels:

~~~text
Pod -> CNI/Node -> VPC route -> VPN/private circuit -> on-prem service
~~~

Verify **post-NAT source IPs, return routes, firewalls, IAM, TLS endpoints, log coverage, and data-exchange contracts**. Private circuits guarantee neither encrypted app payloads nor proper secret recipients. Whenever partners shift DNS/IPs/CDNs, re-audit destination allowlists and permitted data flows.

### 11.11. Multi-Cluster and Secret Replication

Across clusters:

- Never replicate shared admin secrets across all clusters routinely.
- Scope identities/roles per cluster, environment, and trust domain.
- Sync secrets only when business-justified with matched encryption, audits, and rotation.
- Verify Service Exports/Gateways/DNS never leak old grants onto new endpoints.
- During DR failover, confirm matching recipients, certs, and egress parity.
- Audit secret access by **cluster ID, workload UID, and timestamp**.

**HA/DR must never introduce looser secret-egress paths than production.** Maintain full security policy parity on backup routes.

## 12. Safe Lab: Blocking Wrong Egress Targets and Catching Synthetic Markers

### 12.1. Purpose

Two **independent parts**:

**Part A — Network:** use a Kubernetes sandbox proving workloads connect **only to approved services**, never out-of-policy services. **Zero real secrets needed** for NetworkPolicy testing.

**Part B — Data:** place a **non-credential secret marker** inside sample events, testing redaction and DLP decisions prior to sink delivery. Part B runs **100% offline**, never transmitting markers across the Internet or external endpoints.

Prerequisites:

- Dedicated lab cluster or owned namespace whose CNI **enforces Kubernetes NetworkPolicy**.
- Approved images (illustrative tags shown here; production demands digest pinning, scans, and policy).
- Zero production secrets, real tokens, real keys, or customer data.
- Never alter network policies on production namespaces, DNS/CNI components, or unrelated workloads.
- Without a cluster, execute Part B using **decision matrices/synthetic events** without running `kubectl`.

### 12.2. Topology

~~~mermaid
flowchart LR
  C["test-client Pod\nno real secret"] --> NP{"Egress NetworkPolicy"}
  NP -- "TCP/8080 approved" --> AS["approved-sink\nService/Pod"]
  NP -. "TCP/8080 denied" .-> US["unapproved-sink\nService/Pod"]
  C --> DNS["Cluster DNS\nallowed explicitly"]
  DLP["Synthetic DLP check\nredact before export"] -. "Decision only, offline" .-> C
~~~

For **denied paths**, failed connections represent success. Never route tests toward real external "unapproved" servers—unnecessary and risky.

### 12.3. Sandbox Workload Manifests

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secret-egress-lab
  labels:
    purpose: synthetic-egress-training
---
apiVersion: v1
kind: Pod
metadata:
  name: approved-sink
  namespace: secret-egress-lab
  labels:
    app: approved-sink
spec:
  automountServiceAccountToken: false
  containers:
    - name: http
      image: python:3.12-alpine
      command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
      ports:
        - containerPort: 8080
      securityContext:
        runAsUser: 10001
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Pod
metadata:
  name: unapproved-sink
  namespace: secret-egress-lab
  labels:
    app: unapproved-sink
spec:
  automountServiceAccountToken: false
  containers:
    - name: http
      image: python:3.12-alpine
      command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
      ports:
        - containerPort: 8080
      securityContext:
        runAsUser: 10001
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Pod
metadata:
  name: test-client
  namespace: secret-egress-lab
  labels:
    app: test-client
spec:
  automountServiceAccountToken: false
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsUser: 10001
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Service
metadata:
  name: approved-sink
  namespace: secret-egress-lab
spec:
  selector:
    app: approved-sink
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: unapproved-sink
  namespace: secret-egress-lab
spec:
  selector:
    app: unapproved-sink
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
~~~

**Not production manifests:** lacks resource quotas, requests/limits, readiness probes, pinned image digests, full hardening, and tracing. The Python HTTP server tests HTTP connectivity only—**never send real tokens to it**.

### 12.4. Baseline Check Before Network Policies

Inside an authorized cluster:

~~~bash
kubectl get pods -n secret-egress-lab -o wide
kubectl get services -n secret-egress-lab
kubectl get endpointslices -n secret-egress-lab

kubectl exec -n secret-egress-lab test-client -- \
  wget -T 3 -qO- http://approved-sink:8080/

kubectl exec -n secret-egress-lab test-client -- \
  wget -T 3 -qO- http://unapproved-sink:8080/
~~~

Prior to adding policies, both calls **may** succeed if default CNI rules allow Pod communication and Services are ready. **Do not assume every cluster permits open traffic by default**—existing policies might block traffic beforehand.

### 12.5. Applying Section 11 Policies

Apply the three policies from Section 11 in `secret-egress-lab`: `test-client` default-deny egress, allow `approved-sink:8080`, and allow cluster DNS (tuned for your CNI/CoreDNS).

Re-run the two checks from 12.4. Expectations:

| Client | Destination | Expected Outcome |
|---|---|---|
| `test-client` | `approved-sink:8080` | **Allow** if source egress and target ingress align |
| `test-client` | `unapproved-sink:8080` | **Deny** (absent from egress allowlist) |
| `test-client` | Approved DNS resolver | **Allow** for hostname lookup |
| `test-client` | Unlisted external Internet | **Deny**, barring host exceptions |

If **`unapproved-sink` stays reachable**, inspect **overlapping NetworkPolicies selecting `test-client`, CNI enforcement, NAT/Service translation, and labels**. If **DNS fails** while direct Pod IPs work as expected, adjust DNS rules to the actual resolver instead of opening all egress.

### 12.6. Limits of NetworkPolicy Testing

NetworkPolicy results **prove only CNI path reachability**. They **do not prove** DLP spotted tokens in payloads, nor do they enforce bucket/tenant resource permissions.

An `approved-sink` can still receive **forbidden secrets** if apps ship them—hence Part B enforces pre-serialization redaction and data-policy checks.

### 12.7. Synthetic Dataset for DLP Tests

~~~json
[
  {
    "id": "T01",
    "destination": "approved-sink",
    "field": "request_id",
    "value": "req-001",
    "data_class": "operational_metadata"
  },
  {
    "id": "T02",
    "destination": "unapproved-sink",
    "field": "debug_note",
    "value": "TRAINING_SECRET_MARKER_2026_001_NOT_A_CREDENTIAL",
    "data_class": "synthetic_sensitive_marker"
  },
  {
    "id": "T03",
    "destination": "approved-sink",
    "field": "authorization",
    "value": "Bearer TEST_TOKEN_NOT_VALID",
    "data_class": "synthetic_auth_header"
  },
  {
    "id": "T04",
    "destination": "approved-sink",
    "field": "error_category",
    "value": "upstream_timeout",
    "data_class": "operational_metadata"
  }
]
~~~

Expectations:

- T01 and T04 pass into allowlisted logs if policy permits.
- T02 triggers **deny for unapproved destination**, keeping the raw marker out of production-style alerts.
- T03 illustrates **synthetic auth data**: real tokens belong strictly in calls to **exact auth/resource servers**, never telemetry sinks—log outputs must omit/redact `Authorization`.

**Naming a lab pod `approved-sink` does not make it a valid bearer-token resource server.** Separate *permitted network routes* from *authorized credential disclosure*.

### 12.8. Data Export Guard Pseudocode

~~~text
function safeOutbound(workload, destinationId, payload):
    policy = policyRegistry.lookup(workload, destinationId)
    if policy is missing or expired:
        return BLOCK("destination not approved")

    verified = resolveAndVerifyRecipient(policy)
    if not verified:
        return BLOCK("recipient identity not verified")

    classification = classifyPayload(payload)
    if classification contains forbiddenSecretClassFor(policy):
        recordEventWithoutRawSecret(workload, policy, classification)
        return BLOCK("unauthorized data class")

    safePayload = serializeOnlyApprovedFields(payload, policy)
    if safePayload contains unexpected credential fields:
        return BLOCK("unexpected credential field")

    return SEND_WITH_TLS_VALIDATION(safePayload, policy)
~~~

This is **educational pseudocode**, not a complete URL/TLS/DLP library. Real code must handle **DNS/redirects/rebinding, encoded content, streaming, parser errors, caller auth, recipient identity, failures, and race conditions**. Prefer security-reviewed egress clients/gateways over hand-rolled transport security.

### 12.9. Defensive Test Suite

| ID | Check | Expected |
|---|---|---|
| E01 | Client→`approved-sink` pre-policy | May allow depending on baseline |
| E02 | Client→`unapproved-sink` pre-policy | May allow depending on baseline |
| E03 | Client→`approved-sink` post-policy | Allow |
| E04 | Client→`unapproved-sink` post-policy | Deny |
| E05 | Approved DNS post-policy | Allow |
| E06 | Out-of-scope DNS | Deny via appropriate control |
| E07 | Out-of-allowlist host/IP | Deny |
| E08 | Approved domain with wrong TLS peer | Deny without disabling verification |
| E09 | Approved host redirects to unapproved origin | Do not forward secrets; deny/review |
| E10 | Synthetic secret inside URL query | Redact/deny log/export |
| E11 | `Authorization` field in telemetry | Omit/redact |
| E12 | Known synthetic marker to unapproved host | Block + keep raw payload out of events |
| E13 | Known synthetic marker to approved telemetry | Omit/redact unless explicitly justified |
| E14 | Random non-secret request ID | Do not false-block purely on entropy |
| E15 | Upload to approved service, wrong tenant | Deny via resource/recipient policy |
| E16 | Alternate direct NAT path | Deny if gateway is mandatory |
| E17 | Out-of-policy IPv6 destination | Deny via IPv6 controls |
| E18 | Simulated Pod `hostNetwork`/secondary NIC | Covered by compensating controls |
| E19 | DLP engine timeout on high-risk export | Fail-safe per risk policy |
| E20 | Missing DLP collector heartbeat | Raise coverage alert; never assume zero traffic |
| E21 | Expired short-lived token | Rejected at identity/server layer |
| E22 | Audience-matched token to auth endpoint | Controlled allow without raw logging |
| E23 | Cloud storage valid host, wrong bucket | Resource policy deny |
| E24 | CI artifact containing fake marker | Scanner flags pre-publish |
| E25 | Proxy logs clean request | Minimal status/route metadata only |
| E26 | Recycled Pod IP | Correlate using Pod UID/event timestamps |
| E27 | DNS queries holding synthetic marker | Detect anomaly without logging unneeded strings |
| E28 | Unauthorized SA hits secrets manager API | RBAC/IAM deny |

**E08–E09, E16–E19, E21–E24, and E27–E28** represent simulated checks where labs lack matching components. Never test with real credentials, break production DNS, or modify live cloud routes.

### 12.10. Cleanup and Evidence Retention

Archive **approved manifests, effective policy states, Pod/Service endpoints, positive/negative test outputs, and redacted DLP events**. Delete only resources in your lab namespace—never touch shared or production namespaces.

Lab reports should answer: **Which paths did NetworkPolicy stop? Which payloads did data guards stop? Where are encrypted/body payloads still blind? If a sink is allowed yet credentials aren't, which layer blocks them?**

## 13. Telemetry, SIEM, and Detecting Potential Secret Leaks

### 13.1. Every Log Stream Shows Only Part of the Picture

| Source | Evidence Provided | Cannot Prove Alone |
|---|---|---|
| **Secret manager audit** | Which role read which secret and when | Where the secret went afterward |
| **Application audit** | API call, destination ID, classification | Underlying network path lacking trace |
| **HTTP/egress proxy logs** | Host/method/status/route, policy verdict | Opaque TLS bodies or unproxied paths |
| **DLP events** | Class/fingerprint/destination/verdict at scan hop | Whether encrypted/bypass traffic was scanned |
| **CNI/NetworkPolicy logs** | Pod/IP/port/allow-deny per plugin | Secret bytes or business authorization |
| **Cloud VPC flow logs** | Tuples/bytes across capture hop | Pod identity behind NAT, TLS contents |
| **DNS logs** | Queried hostnames, latency/rcode | Whether TCP succeeded or secrets rode TLS |
| **SWG/CASB** | Web/SaaS calls or cloud objects per integration | Private/network paths outside scope |
| **CI logs/scanners** | Secrets in artifacts/configs/commits scanned | Runtime runtime leaks |
| **Kubernetes/cloud audit** | Policy edits, secret IAM, route/SG changes | Whether payloads actually leaked |
| **Destination resource audit** | Bucket/topic/API read/write, principal/tenant | Pre-NAT requester without identity map |
| **Collector heartbeat** | Telemetry pipeline health | Zero traffic during logging silences |

Concluding a secret traveled outward requires **content-layer or secret-source evidence** (where plaintext inspection is authorized) paired with **destination/outcome evidence**. Seeing a `TCP/443` flow or DNS lookup **never proves secret payloads exited**.

### 13.2. Time and Identity Correlation

Legitimate sequence:

~~~text
10:00:00Z  secret-manager: workload orders-api reads secretRef=api-a/read
10:00:01Z  app-egress: orders-api plans destination=api-a, route=/v1/order
10:00:01Z  CNI: orders-api PodIP 10.244.1.12 -> egress-gw TCP/443 allow
10:00:02Z  proxy: peer=api-a.example.test TLS verified, status=200
10:00:02Z  app: data_class=non-sensitive-order-ref, action=completed
~~~

This suggests a **compliant flow** assuming resource policies, scopes, and ownership verify cleanly—still never infer whether `secretRef` entered the payload itself versus authenticating the call.

Suspicious sequence:

~~~text
10:05:00Z  secret-manager: workload exporter reads prod-secretRef
10:05:02Z  CNI: exporter -> unapproved external IP TCP/443 allow
10:05:03Z  app-egress: destination not registered
10:05:03Z  proxy: no event
10:05:04Z  collector-health: healthy
~~~

This marks a **suspicious sequence**, not automatic confirmed exfil. Inspect effective routes, NAT, source payload checks, TLS peer, and app activity; for critical secrets under credible risk, trigger **proportionate containment/rotation** per playbook.

### 13.3. Event-Time Pod IP and NAT Mapping

In Kubernetes:

- Pod IPs get **recycled** to new Pods after termination.
- Many Pods share a **Node/NAT public IP** on egress.
- CNI overlays can make VPC flow logs show only **Node-to-Node tunnel IPs**.
- `hostNetwork`/secondary NICs sit outside standard capture scopes.

Join forensics on **cluster ID, namespace, Pod UID, Node, Pod IP, service account, IPAM lease times, NAT records, and event timestamps**. **Never treat today's Pod snapshot** as attribution for last week's flows.

### 13.4. Useful Alerts

| Rule | Inputs | What to Investigate |
|---|---|---|
| Secret access → unapproved egress | Secret manager + app/CNI flows | Possible credential export |
| DLP matched known secret at boundary | DLP fingerprint + destination | Sensitive match inside scanned payload |
| New target for secret-bearing workload | Flow/DNS baseline + asset inventory | Shadow integration or route drift |
| Direct DNS/DoH bypassing resolvers | Network/endpoint logs | Policy bypass or misconfiguration |
| Byte spike to partner/VPC peer | Cloud flows + app audit | Bulk export, backup, or data shift |
| Egress proxy drops while NAT rises | Proxy + CNI/VPC telemetry | Direct bypass or collector breakage |
| `Authorization` header lands in APM | Log pipeline scanner | Redaction gap leaking into telemetry |
| CI artifact holds credential shape | Pre-publish scanner | Public/internal artifact leak risk |
| Broad egress rule or SG added | Kubernetes/cloud audit | Trust-boundary weakening |
| Pod suddenly requests unused Secrets | Kubernetes/secret-manager audit | Over-privilege or compromise |
| Missing collector heartbeat | Exporter health/ingestion | Blind spot, not zero traffic |

Factor **expected workload/time-of-day behavior** into alerts. Valid backups produce byte spikes; require **identity, destination, and data checks** instead of equating bytes with intrusion.

### 13.5. Secret-Free SIEM Event Example

~~~json
{
  "event_type": "possible_secret_egress",
  "event_time": "2026-11-28T06:15:00Z",
  "workload": {
    "cluster": "training-cluster",
    "namespace": "payments",
    "pod_uid": "synthetic-pod-uid-001",
    "service_account": "payments-api"
  },
  "destination": {
    "class": "unapproved_external",
    "host": "unapproved.example.test",
    "resource_tenant": "unknown"
  },
  "detection": {
    "class": "credential_like_payload",
    "confidence": "high",
    "match_reference": "fingerprint-ref-001",
    "raw_secret_logged": false
  },
  "network": {
    "protocol": "HTTPS",
    "observed_at": "approved_egress_proxy",
    "decision": "blocked"
  },
  "evidence_quality": "payload_inspected_at_authorized_boundary",
  "synthetic": true
}
~~~

Never record **raw credentials**, and avoid copying host/tenant identifiers into unsecured tickets if they expose personal data. Production confidence values require **explicit scales** and auditable detector logic.

### 13.6. Coverage SLOs/Metrics Beyond Raw Alert Counts

Track:

- % workloads with **assigned egress owners and approved destination registries**.
- % high-risk workloads with **verified default-deny** via negative tests.
- % outbound bytes/requests with **route/peer identity** observable at boundaries.
- DLP **precision/false-positive rates** by data tier.
- % APM/log events confirmed **redacted pre-export** via canary tests.
- Token lifetimes and % secrets with rotation owners.
- **Mean time to contain/rotate** upon confirmed exposure.
- Overdue or ownerless exceptions.
- Collector heartbeats, ingestion lag, and alternate-path coverage.

**Never celebrate "0 detected leaks" if 30% of traffic skips DLP visibility.** Always state **denominators and blind spots**.

### 13.7. Privacy in DLP and Observability

Detectors inspect sensitive user records and live credentials, requiring:

1. Processing solely at **authorized hops with clear purpose**.
2. Restricting personnel access to **matched snippets** and fingerprint keys.
3. Enforcing **data minimization**, redaction, and bounded retention.
4. Separating **operational telemetry** from restricted forensic evidence stores.
5. Never capturing full packets or enabling broad user TLS interception outside policy.
6. Auditing DLP/SIEM vendors for tenant isolation, subprocessors, residency, and deletion guarantees.

## 14. Threat Modeling with STRIDE and Attack Trees

### 14.1. What Assets Are Protected?

- Secret values and **the control to use/revoke** them.
- IAM principals/workload identities reading or issuing secrets.
- Source code, CI pipelines, container images, and runtime memory.
- Approved recipient/tenant/resource IDs.
- Routes, DNS, firewalls, proxies, and egress policies.
- DLP detectors, fingerprint keys, and log/evidence stores.
- Customer records and workflows accessible via those credentials.

Trust boundaries: **Secret store → workload**, **workload → proxy**, **proxy → cloud/Internet/private peer**, **app → APM/CI/third parties**, **exports → storage tenants**.

### 14.2. STRIDE

| STRIDE | Scenario | Mitigations |
|---|---|---|
| **Spoofing** | Sending tokens to fake hosts/recipients or spoofing trusted headers | TLS peer validation, audience binding, safe redirects |
| **Tampering** | Altering egress allowlists or redaction rules | IaC/GitOps reviews, RBAC/admission, audit |
| **Repudiation** | Secret surfaces at vendor without job attribution | App request IDs, workload identity, resource audits |
| **Information disclosure** | Credentials in URLs/logs/telemetry or arbitrary HTTPS uploads | Source redaction, DLP, destination policies |
| **Denial of service** | Capacity-starved fail-closed DLP breaking APIs | Risk-tiered failure modes, scaling, circuit breakers |
| **Elevation of privilege** | Leaked long-lived broad key enabling admin actions | Least privilege, workload identity, short TTL, revocation |

### 14.3. Defensive Attack Tree

~~~mermaid
flowchart TD
  A["Secret risks exiting trust boundary"] --> B{"Originating flow"}
  B --> C["App/SDK accidentally logs\nor embeds in request"]
  B --> D["Privileged workload abused"]
  B --> E["Route/proxy bypassed\nto unapproved target"]
  B --> F["Third-party storage/CI\nmisconfigured policy"]
  C --> C1["Schema allowlists,\nsource redaction"]
  D --> D1["Least-privilege identity,\nsecret access audits"]
  E --> E1["Network egress deny,\nTLS peer/target checks"]
  F --> F1["Resource IAM,\nartifact scans, retention"]
  C1 --> G["DLP + correlation + incident response"]
  D1 --> G
  E1 --> G
  F1 --> G
~~~

This is a **defensive model**, not an exploitation guide. Always pair findings with **conditions and controls**; never assume a new host or HTTP 200 proves real credentials leaked.

### 14.4. Risk Matrix

| ID | Risk | Condition | Impact | Control |
|---|---|---|---|---|
| SEC-01 | Token in URL | Query/path logged | Credential exposure | Ban secrets in URLs, structured logging |
| SEC-02 | `Authorization` header in APM | Middleware captures raw headers | Vendor/log exposure | Source redaction |
| SEC-03 | Cross-origin redirect leak | Client forwards credentials blindly | Wrong recipient | Origin-bound redirect policy |
| SEC-04 | Unintended plaintext HTTP | TLS skipped/unverified peer | Interception/MITM | TLS/hostname checks, HSTS where applicable |
| SEC-05 | HTTPS to unapproved domain | Open egress | Encrypted leak path | Default deny and recipient approval |
| SEC-06 | Data embedded in DNS | Unrestricted resolver egress | Sensitive DNS exposure | Managed DNS and anomaly detection |
| SEC-07 | DoH/QUIC bypass | Proxy catches one protocol | Blind spot | Protocol-aware egress controls |
| SEC-08 | Egress gateway bypass | Direct Node NAT/peering route | Policy/DLP skipped | Cloud/CNI direct blocks |
| SEC-09 | CI env dump | Untrusted step/verbose logs | Credentials in logs | CI scoping, masking, scanning |
| SEC-10 | Key baked into container image | Dockerfile copy/build arg | Secret persisted in artifact | Pipeline scans, runtime secret mounts |
| SEC-11 | Overbroad cloud IAM | Leaked token has admin scope | Expanded blast radius | Least privilege, short lifetimes |
| SEC-12 | Broad K8s Secret RBAC | Pods/users list/get Secrets | Credential exposure | RBAC/encryption/admission |
| SEC-13 | Node metadata leak | Pod reaches host/metadata API | Cloud privilege abuse | Workload identity, metadata blocks |
| SEC-14 | Wrong bucket/tenant | Allowed host, unverified resource | Wrong-party data export | Resource IAM/tenant checks |
| SEC-15 | Analytics SDK ships payloads | Permissive vendor defaults | PII/secret leak | SDK governance, field allowlists |
| SEC-16 | Post-upload DLP only | Async CASB scan | Exposure pre-detection | Pre-export checks + remediation |
| SEC-17 | False-positive blocks | Broad regex/entropy-only rules | Outages/business friction | Contextual rules, staged rollouts |
| SEC-18 | Hidden-payload false negatives | Encrypted/binary/unparsed traffic | Blind spots | Source checks, coverage metrics |
| SEC-19 | Exposed DLP fingerprint store | Weak hashes/broad access | Reveals known secrets | HMAC, key controls, tight ACLs |
| SEC-20 | Excessive log retention | Raw tokens indexed/backed up | Long-tail exposure | Source redaction, retention/revocation |
| SEC-21 | Recycled Pod IPs | SIEM uses current snapshot | Wrong workload blocked | Pod UID, event-time IPAM |
| SEC-22 | DR policy divergence | Failover takes unguarded route | Policy bypass | Policy parity, DR game days |
| SEC-23 | Unapproved connector/webhook | Self-configured integrations | Secret pushed out of scope | Connector allowlists, payload schemas |
| SEC-24 | Blindly trusted VPC peering | Missing app/data classification | Private exfiltration | Transit firewalls, IAM, source DLP |

### 14.5. Assessing Severity by Secret Usability

Avoid rigid severity rankings strictly by **secret category**. Compare:

- **Short-lived read-only test tokens** with narrow audiences carry lower impact than production admin tokens—still rotate if misrouted.
- **Refresh tokens** or long-lived cloud keys pose sustained risk despite tiny byte size.
- **Signing/decryption private keys** may force rotating certificates and distrusting signed outputs.
- **Expired credentials** carry low active misuse risk yet reveal **broken redaction pipelines** needing fixes.
- **Shared keys** across apps multiply blast radius and complicate rotation—split secret ownership.

During incidents, weigh **privileges, lifetime, scope, destination, observed evidence, and revocability** together.

## 15. Incident Response When Suspecting Network Secret Exposure

### 15.1. Classifying Findings

| State | Example | Evidence Level |
|---|---|---|
| **Exposure possibility** | `TCP/443` egress to unfamiliar host from secret-bearing Pod | Network anomaly; payload unknown |
| **Policy/control gap** | App enables raw `Authorization` logging without observed output yet | Config flaw needing remediation |
| **Detected secret in inspected payload** | DLP matches credential fingerprint at boundary | Evidence secret entered scanned body |
| **Confirmed disclosure** | Credential found in external logs, bucket, or unapproved recipient | Proven exit outside boundary |
| **Confirmed misuse** | API/IAM audits show unauthorized credential calls | Active abuse; scope actions immediately |
| **Insufficient visibility** | Gateway logs missing, collector down, opaque TLS | Unknown; never declare safe |

Never wait for **misuse evidence** before revoking a live critical credential with **confirmed disclosure**. Conversely, never cry data breach purely from an unfamiliar egress IP without content/data proof—even if risk-based containment applies.

### 15.2. Response Workflow

~~~mermaid
flowchart TD
  A["Alert: possible secret egress"] --> B["Triage: classify evidence,\nowner, scope, data class"]
  B --> C{"Live credential\nor sensitive data exposed?"}
  C -- "Yes / credible high risk" --> D["Contain route/source\nand revoke/rotate secret"]
  C -- "Unclear" --> E["Preserve evidence\nand investigate without raw sharing"]
  D --> F["Audit usage and external recipient\nscope/retention"]
  E --> F
  F --> G["Fix root cause: code/redaction,\nnetwork/DLP/IAM policy"]
  G --> H["Verify positive + negative tests,\nrestore controlled service"]
  H --> I["Postmortem, expiry, detection improvements"]
~~~

### 15.3. Step 1 — Triage and Scoping

Verify:

1. **Secret class:** token, password, refresh token, key material, signed URL, or other data?
2. **Owner and authority:** issuer, privileges, environment, resources/scopes.
3. **Destination:** hostname, account/tenant/bucket/topic, trust domain; authorized or not?
4. **Path:** app, APM, CI, browser, webhook, DNS, cloud egress, proxy, private peer.
5. **Exposure window:** start/end timestamps; is the credential still live?
6. **Evidence state:** confined to a secure forensic vault or copied into SIEM/chats?
7. **Availability impact:** will immediate revocation break critical paths or recovery?

For high-privilege secrets or private keys you cannot safely discount, engage incident owners and start rotation prep immediately while deeper investigation proceeds.

### 15.4. Step 2 — Precision Containment

Actions under IR/change authority:

- **Block connections** to unauthorized destinations at app egress, CNI/firewalls, and gateways.
- Disable **faulty connectors, webhooks, or CI jobs** emitting sensitive payloads.
- Turn off **verbose debug request logging** while keeping essential audit metadata.
- Isolate compromised workloads or narrow IAM roles.
- Stop wrong-bucket/tenant writes via resource policies.
- Tighten egress exceptions and direct NAT/VPC routes.
- Deploy source payload schema redaction rather than proxy DLP bands-aids alone.

**Never shut down all cluster DNS, networking, or secret managers** over one broken integration—balance impact against risk.

### 15.5. Step 3 — Revoke/Rotate in Proper Order

Providers vary in rotation/revocation semantics. Standard flow:

~~~text
Incident: prod API credential exposed

Identify:
  credential owner and issuing authority
  current scope/audience/expiry
  all authorized consumers

Contain:
  stop unauthorized export path
  restrict identity/resource permissions if needed

Rotate:
  provision replacement with least privilege
  update legitimate consumers via secret manager
  verify authorized functionality
  revoke/disable leaked credential

Verify:
  old credential no longer authenticates where expected
  audit past use and alert on attempted reuse
  check logs/artifacts/third-party copies
~~~

Under severe risk, **immediate revocation** outranks graceful rollout. Multi-service shared keys may need controlled **emergency dual-key overlap** under tight monitoring. Keep retired credentials out of postmortem docs.

For **signing keys/certificates**, evaluate cert chains, trust stores, signed artifacts, and CRL/OCSP revocation. For **database passwords**, check active sessions, privileges, audits, and connection pools.

### 15.6. Step 4 — Audit Misuse and Outbound Data

Look beyond whether the token leaked:

- API/IAM/DB actions by that principal during the **exposure window**.
- Source IPs, request IDs, user agents, and tenants—remembering **NAT/shared IPs aren't unique identities**.
- Any resource reads/writes, privilege escalations, or bulk exports.
- If sent to a vendor, review **storage locations, retention, replication, and access audits** under contracts/law.
- Was data end-to-end encrypted? Who holds decryption keys?
- Any compliance/breach notification duties? Consult legal and organizational policy.

**Never exaggerate into "confirmed exploitation"** from exposure alone. Equally, never cite a 4xx origin response to claim no logs/proxies captured the secret—gateways often log requests before backend rejection.

### 15.7. Step 5 — Remediating Copies in Logs/Artifacts

Where raw secrets landed:

- **SIEM/APM:** lock down view permissions, purge via APIs per policy, verify backups/replicas where feasible.
- **CI artifacts/registries:** invalidate links, remove/quarantine artifacts, rebuild clean images without secrets.
- **Object stores:** lock/quarantine, delete within retention/immutability limits, check versioning/replication.
- **Chat/tickets/email:** restrict access, halt forwarding, handle notifications and copies.
- **Third-party SaaS:** engage vendor security/owners regarding storage, retention, and deletion.

Whenever full deletion is impossible, **credential revocation/rotation becomes paramount**. Document clearly what was verified vs. unverified.

### 15.8. Step 6 — Root Cause and Regression Checks

| Root Cause | Durable Fix |
|---|---|
| Token in URL | Switch client auth pattern; scrub URL logs |
| Bodies/headers in APM | Field allowlists and pre-export redaction |
| Credential forwarding on redirects | Origin-bound client policies, integration tests |
| Allow-all egress | NetworkPolicy/SWG/cloud firewall allowlists + negative tests |
| Proxy bypass | Block direct NAT/peering paths; route governance |
| Chatty third-party SDK | Vendor SDK configs, schema allowlists, egress rules |
| CI logs leaking secrets | Job scoping, masking, artifact scans, OIDC federation |
| Wrong SaaS tenant/bucket | Resource IAM, destination registry, tenant checks |
| Static long-lived creds | Workload identity / short-lived tokens + rotation |
| Noisy DLP false positives | Context-aware tuning, time-bound controlled exceptions |
| Blind spots on bypass paths | CNI/cloud/app telemetry and collector heartbeats |

Post-fix checks:

1. Approved API still works normally with scoped audience-bound tokens over TLS.
2. Unauthorized destinations are blocked at the network layer.
3. Secrets no longer appear in logs, traces, or artifacts.
4. DLP alerts contain zero raw credentials.
5. Direct IPs, alternate DNS, private VPCs, IPv6, and redirects cannot bypass.
6. Old credentials are confirmed revoked per provider semantics.
7. Monitoring/telemetry cover paths cleanly with exceptions documented.

### 15.9. Minimal Incident Report

~~~text
Incident ID: IR-SECRET-EGRESS-EXAMPLE
Severity: preliminary (reviewed by incident commander)
Credential class: API token, not included in report
Owner: application + IAM
Destination: approved/unapproved/unknown
Evidence:
  DLP fingerprint ref / audit event IDs / flow IDs
  no raw credential in shared report
Exposure window: start/end or unknown
Containment: completed/in progress
Revocation/rotation: completed/in progress/not applicable
Suspected misuse: evidence-based / unknown
Root cause: code/config/egress policy/vendor logging
Affected data/resources: confirmed/possible/unknown
Remediation owner, validation and exception expiry
~~~

**Reports must state uncertainty honestly** whenever payload, recipient, or credential-use proof is missing. Close incidents only when **leak paths are closed, credentials secured, and negative tests confirm live controls**—not merely when alerts stop firing.

## 16. Operational Scenarios and Handling

### Scenario A — API Key Appears in HTTP Client URL

A service passes its key in the query string calling a vendor. All requests use HTTPS and succeed, yet ops spots query strings in APM traces/access logs.

**Analysis:** **Exposure via telemetry**, despite intact TLS. Eliminate query-string auth, switch to API-supported auth headers, redact traces/logs **pre-export**, trace every log sink, and **rotate the key** per risk. Never dismiss it saying "no harm since HTTPS was used".

### Scenario B — Cross-Host Redirect Carrying `Authorization` Header

An integration redirects validly to a CDN download URL, yet a custom HTTP client copies all headers across the redirect, handing the main API's bearer token to an unauthorized CDN.

**Analysis:** Enforce **origin-bound credential forwarding**. Strip auth headers across origin changes lacking explicit contracts; validate TLS peers per hop; check destination logs. Reproduce safely in sandboxes using placeholder tokens, never real keys.

### Scenario C — Telemetry Exporter Holds Separate Egress

An app runs default-deny egress allowing only API-A. However, its APM sidecar reaches the Internet and captures full HTTP headers—shipping API-A's tokens into vendor telemetry.

**Analysis:** The app calls its business target properly, yet **telemetry forms an independent data path**. Put redaction inside the producer/sidecar, tighten export schemas, scope collector egress, and purge vendor copies. Editing app NetworkPolicy alone misses this.

### Scenario D — DLP Flags a Hash Checksum as a Token

A pipeline uploads artifacts containing SHA-256 checksums; an entropy detector fires "high-confidence credential", blocking deploys.

**Analysis:** Randomness does not make a checksum a credential. Tune **context, formats, and field classifications**; validate rules with synthetic corpora rather than punching global pipeline allow-alls. Keep strict blocks on private keys and known secret patterns.

### Scenario E — Network Egress Clean, Wrong Cloud Storage Account

An app reaches only the approved object-storage hostname, yet an SDK misconfiguration targets a bucket in a non-contracted account. Firewalls and TLS both report `PASS`.

**Analysis:** **Real destinations are resources/tenants**, not hostnames alone. Enforce resource-level IAM/endpoint policies, destination registries, and bucket-owner validation. If secrets/sensitive files landed there, treat as **confirmed disclosure** and rotate/revoke keys.

### Scenario F — DoH Silences DNS Security Dashboards

A dependency runs DoH to an unlisted resolver. CoreDNS logs miss the new domain while VPC flow logs show outbound HTTPS.

**Analysis:** DNS telemetry covers **only managed resolvers**. Audit SDKs, egress paths, and DoH settings; enforce DNS policies across apps, cloud firewalls, and SWGs. Never assume DoH holds secrets purely from TLS flow metadata; inspect DNS metadata via authorized endpoint controls where needed.

### Scenario G — Secret Leaked Into CI Build Artifacts

A CI build bundles configs/environment files for reviewers. Pre-publish scans flag a live credential inside the archive.

**Analysis:** Halt publishing, quarantine/delete existing artifacts, **revoke/rotate** the credential, audit download logs, and fix bundle generators and runner privileges. Repo scanning alone fails when secrets appear **at runtime in CI outputs**.

### Scenario H — Kubernetes Pod Reads Node Metadata Credentials

An ordinary workload can reach node metadata or hold broad IAM rights alongside open Internet egress.

**Analysis:** Two combined flaws amplify blast radius: **over-privileged identity** and **unrestricted egress**. Enforce scoped workload identities, provider metadata blocks, Pod Security, default-deny egress, and cloud API audits. Never cite one NetworkPolicy to prove all host/metadata paths are closed.

### Scenario I — DLP Proxy Outage Triggers Direct Internet Fallback

When the proxy saturates, an HTTP client falls back directly to the Internet; business calls keep running while DLP telemetry drops.

**Analysis:** Likely a **fail-open bypass** via unapproved fallback. Block direct NAT/egress at CNI/cloud firewalls; configure bounded queues, timeouts, and risk-tiered fail-safe rules. Check whether sensitive payloads actually exited, while containing the bypass promptly.

### Scenario J — Private Peering Assumed "Internally Trusted"

A production cluster peers with a partner VPC. Developers push unredacted debug archives containing access tokens over RFC1918 IPs.

**Analysis:** Trust boundaries follow **organizations, accounts, and data contracts**, not RFC1918 space. Scope peering prefixes and outbound service roles, scrub bundles, and enforce mTLS/IAM plus data classification. If tokens reached the partner, check retention contracts and rotate.

### Scenario K — Zero Proxy Secret Alerts While App Exports Over `hostNetwork`

Egress proxy DLP shows zero hits, yet app logs show a worker pushing full configs to a private endpoint over `hostNetwork`, skipping the proxy.

**Analysis:** DLP **lacked visibility on that alternate path**. Check Pod network modes, routing, VPC flows, resource ownership, and transferred data. Close direct paths, restrict `hostNetwork`, and keep app-layer classification checks active pre-export.

### Scenario L — HTTPS Inspection Spots Tokens While Creating Privacy Exposure

Security enables blanket TLS inspection and dumps full decrypted payloads for forensics. While catching several credentials, the proxy turns into a huge toxic store of secrets/PII.

**Analysis:** Inspection introduces its own **trust boundary and privacy liability**. Enforce data minimization, redaction, strict ACLs, short retention, and scoped inspection points. Store fingerprint references instead of raw credentials.

### Scenario M — Vendor Telemetry Written to Wrong Tenant

An APM SDK hits the vendor's exact hostname, yet an API key targets a subsidiary/partner tenant. Domain-based firewall DLP lets it through.

**Analysis:** **Tenant identity** is integral to recipient validation. Govern SDK project/tenant configs and token scopes, audit destinations in app logs, and inspect vendor access/retention. Domain allowlists miss multi-tenant routing.

### Scenario N — Same Token Reused in Production and Staging

Staging allows broad test egress. A staging debug logger ships a production token—copied down earlier—into external test logs.

**Analysis:** Broken **environment isolation**. Mint distinct credentials per environment with separate audiences/scopes; rotate the prod token, segregate secret stores/CI access, and block staging from reading prod data. Loose staging egress must never expose production secrets.

### Scenario O — Presigned URL Pasted in Team Chat

An active presigned download URL gets pasted into a shared debug channel. Even without an IAM access key, it grants temporary file access.

**Analysis:** Treat **presigned URLs as capability credentials**. Bind short TTLs, exact object/method scopes, sharing bans, log redaction, and revocation (including moving objects/changing policies or expiring links per provider mechanics for sensitive leaks).

### Scenario P — High Byte Volumes on Flow Logs Without DLP Payload Visibility

A Pod sends 800 MB via TLS to an unfamiliar endpoint. Flow logs show volume while app/DLP logs lack payload bodies. Team declares customer records stolen.

**Analysis:** Treat as a **serious anomaly** requiring triage without overstating payload proof. Correlate scheduled jobs, target/tenant, resource audits, and data classification. Risk-based containment may fit; report honestly as a **possible export** pending payload/resource verification.

### Scenario Q — IPv4 Egress Blocked While IPv6 Stays Open

Dual-stack workloads reach destinations over IPv6 despite IPv4 firewall blocks on the corresponding hosts.

**Analysis:** Policies must audit **IPv4/IPv6 routes, DNS A/AAAA, CNI `ipBlocks`, and dual-stack firewalls**. Negative-test both address families instead of copying IPv4 rules blindly.

### Scenario R — Naive DLP Breaks Valid Token-Based Integrations

A DLP rule blocks every `Authorization` header across all HTTPS calls, breaking legitimate requests from apps to API-A.

**Analysis:** DLP **must not break authorized auth flows**. Build **recipient-aware policies**: permit API-A tokens solely toward API-A's verified endpoint while blocking them from telemetry/unapproved targets and scrubbing logs everywhere. Use high-confidence exact/destination matching rather than blocking all tokens globally.

### Scenario S — DLP Alert Leaks the Captured Secret Itself

A detector catches a live credential and sends an alert holding the literal token into SIEM/Slack, multiplying copies across tooling.

**Analysis:** **Secondary exposure via security telemetry.** Keep raw secrets out of alerts; emit class + fingerprint references, tighten alert ACLs, rotate the token, fix the alerting pipeline, and scrub copies.

### Scenario T — DR Failover Bypasses Egress Proxy

Primary region routes via central proxy/DLP. During DR failover, secondary subnets route directly through NAT, letting apps reach SaaS uninspected.

**Analysis:** **Security policy parity** belongs in DR acceptance criteria alongside availability SLOs. Test alternate routes, telemetry, source DLP, recipient checks, and rollback—never sign off DR purely from HTTP 200.

## 17. Network Secret-Leak Prevention Checklist

### 17.1. Secret Ownership and Surface Reduction

- [ ] Every credential has an **owner, issuer, purpose, environment, audience, scope, lifetime, and rotation plan**.
- [ ] Zero production secrets stored in source code, CI logs, container images, or staging.
- [ ] Use workload identity/short-lived tokens or secret managers wherever suitable.
- [ ] Least-privilege IAM/RBAC—never grant apps read access to all secrets.
- [ ] Never reuse secrets as user IDs, request IDs, metric labels, or URL query params.
- [ ] Treat presigned URLs as capability tokens with tight TTLs, scopes, and redaction.
- [ ] Maintain revocation/rotation runbooks and usage audits.

### 17.2. Data-Flow and Recipient Governance

- [ ] Every outbound integration specifies an **approved host, service, account, tenant, bucket, topic, and recipient**.
- [ ] Classified allowed **credential types, user data, business data, and diagnostics**.
- [ ] Send tokens strictly to verified audiences/endpoints with TLS cert validation.
- [ ] Block cross-origin redirects from forwarding credentials out of policy.
- [ ] Govern vendor SDKs, webhooks, email, chat bots, and CI artifacts by schema, owner, and retention.
- [ ] Review internal/private VPC peers and on-prem links as **trust boundaries**, never trusting private IPs automatically.
- [ ] Resource IAM/ACLs block wrong buckets/projects/tenants despite network reachability.

### 17.3. Egress Networks and DNS

- [ ] Default-deny egress on high-risk workloads with minimal dependency allowlists.
- [ ] CNI **enforces NetworkPolicy live**, proven via negative tests.
- [ ] Managed DNS resolvers enforced; DoH/DoT/UDP/QUIC addressed in protocol scope.
- [ ] Proxies/SWGs/DLP sit inline with direct bypass blocked at routes/firewalls.
- [ ] Cloud SGs/NACLs/firewalls/peering/VPN/private endpoints cover both IPv4 and IPv6.
- [ ] `hostNetwork`, secondary NICs, and node metadata paths governed explicitly.
- [ ] TLS/mTLS peer verification never disabled to hide errors.
- [ ] DR/failover paths avoid opening wider egress than primary without explicit review.

### 17.4. Redaction, Logging, and DLP

- [ ] Application logs enforce **field allowlists**; scrub `Authorization`/Cookies/secret bodies/queries **pre-export**.
- [ ] APM/OTel spans, metric labels, crash reports, proxy logs, and CI logs store zero raw credentials.
- [ ] DLP combines **exact known secret/fingerprint/pattern/context**, not entropy alone.
- [ ] Fingerprint/HMAC keys and matched content stores stay tightly access-controlled.
- [ ] TLS inspection operates solely where authorized under privacy/legal sign-off.
- [ ] Unparsed encrypted/binary traffic and non-HTTP flows tracked explicitly as coverage gaps.
- [ ] False positives/negatives tracked with metrics, owners, tuning, and exception expiries.
- [ ] DLP alerts **never copy raw secrets** into SIEM/chat.
- [ ] Synthetic canary marker tests verify masking and blocking without real credentials.

### 17.5. Investigation, IR, and Evidence

- [ ] CNI/VPC/DNS/proxy/app/secret-manager/cloud audits correlate cleanly by **event time and workload identity**.
- [ ] Event-time Pod IP/NAT mappings preserved rather than relying on current snapshots.
- [ ] Collector heartbeats deployed with documented telemetry blind spots.
- [ ] Severity distinguishes **possible egress, confirmed disclosure, and confirmed credential misuse**.
- [ ] IR plans cover containment, revocation/rotation, resource audits, vendor retention, and verification.
- [ ] Emergency rollbacks avoid disabling TLS checks, global DLP, or opening allow-all egress.
- [ ] Postmortems record root cause, owners, negative tests, and remediation deadlines.

### 17.6. Acceptance Table

| Item | Required Evidence | PASS When |
|---|---|---|
| Inventory | Secret metadata (no values), owners, recipient registry | Clear who uses each secret for which target |
| TLS trust | Cert validation tests, approved host/redirect policies | Secrets never reach wrong TLS peers |
| Payload controls | Schema redaction tests, synthetic markers | Forbidden fields never leave apps/collectors |
| Egress isolation | Effective CNI/cloud/SWG configs + negative tests | Unapproved targets unreachable |
| Resource access | IAM/bucket/topic/tenant policy checks | Wrong tenants/resources denied |
| DLP | Positive/negative synthetic corpus, precision metrics | Known credential classes caught/blocked cleanly |
| Logs | Proxy/CNI/DNS/app/CI telemetry, zero raw secrets | Sufficient evidence without secondary leaks |
| Coverage | `hostNetwork`/IPv6/private/failover checks | Zero unaccepted blind spots |
| IR readiness | Rotation, revocation, vendor deletion/retention runbooks | Timely containment/rotation verified |
| Lifecycle | Change approvals and exception expiries | No ownerless allow-alls or stale exceptions |

**Never sign off based on one working HTTPS call or a DLP dashboard showing 0 alerts.** Prove secrets **stay out of unintended payloads**, wrong recipients fail, and traffic blind to DLP remains governed by compensating controls.

## 18. Design Exercise and Review Questions

### 18.1. Design Exercise: Securing a Multi-Zone Microservices Platform

Suppose an enterprise runs:

~~~text
Production Kubernetes cluster:
  Orders API -> payment provider (HTTPS)
  Reporting -> approved analytics tenant (HTTPS)
  Audit/logs -> observability SaaS
  Batch exporter -> cloud object storage
  Internal service -> on-prem ERP via private VPN

Secrets:
  Orders has short-lived payment API token
  Reporting has read-only warehouse credential
  CI runner has deployment token
  Workloads use workload identities to read secret manager

Network:
  Primary egress through SWG/DLP
  Node NAT still exists as an alternate route
  DR cluster has different VPC CIDR/egress path
  DNS resolvers and cloud private endpoints

Risk:
  Third-party SDKs emit telemetry
  Some workers run with hostNetwork for legacy reasons
  APM previously captured full HTTP headers
~~~

**Tasks:**

1. Draw a **data-flow diagram**: secret issuer/manager, every workload, every egress hop, and intended recipients.
2. Map **which secret authenticates to which target**, and which secrets must never enter business export payloads.
3. Build a **destination registry** listing hostname, tenant, resource ID, data class, protocol/port, owner, and exception TTL.
4. Design **Kubernetes NetworkPolicy + cloud firewalls** blocking Node NAT bypasses and unapproved destinations.
5. Specify handling for **DNS/DoH, IPv6, VPC peering, private endpoints, and `hostNetwork`**.
6. Explain why **HTTPS cannot replace resource-level authorization** on object storage.
7. Design **app schema/redaction** ensuring APM collects only request IDs, route templates, and statuses—never tokens.
8. Define a **DLP detection policy** for known credentials, suspicious unknown strings, and false-positive tuning.
9. Provide **positive/negative synthetic tests** for valid audience-matched payment API tokens vs. misrouted canary markers to analytics/logs.
10. Specify **CI/CD guardrails** for untrusted PRs, artifact scans, and ephemeral credentials.
11. Design secret-free telemetry correlation across **Pod UID/IPAM/NAT/CNI/app/DLP**.
12. Define **fail-closed/fallback behavior** preserving essential SLOs during SWG/DLP outages.
13. Plan a **DR game day** validating policy parity on backup routes.
14. Write a **revoke/rotate playbook** post-confirmed exposure, including usage audits and vendor log cleanup.
15. Propose **ownership metrics** and recurring exception reviews.

**Passing criteria:** Correct network targets alone are insufficient; payloads and recipient privileges must be governed. Any flow to an approved host hitting the wrong tenant or carrying a prod private key must still fail. Distinguish network denies, DLP content blocks, TLS failures, and app authorization cleanly.

### 18.2. Self-Check Questions

**Q1.** How does a secret differ from a random request ID?

*Hint:* Secrets authorize, sign, decrypt, or authenticate; random correlation IDs carry no authority.

**Q2.** Why can a tiny API key cause worse harm than a multi-GB file?

*Hint:* Impact depends on authority, scope, lifetime, and abuse potential, not byte size.

**Q3.** Does sending a secret over HTTPS to the wrong host still count as a leak?

*Hint:* Yes. TLS protects the wire without verifying whether the recipient should receive that secret.

**Q4.** When is sending a bearer token in an `Authorization` header valid?

*Hint:* When sending the right audience/scope-matched token to the verified resource server per auth protocol.

**Q5.** Why keep tokens out of URL queries?

*Hint:* URLs bleed into access logs, traces, caches, browser history, redirects, and analytics.

**Q6.** Is a POST body inherently safe compared to GET queries?

*Hint:* No. Proxies, APMs, and wrong targets still capture bodies.

**Q7.** When do cross-origin redirects become dangerous?

*Hint:* When HTTP clients forward tokens/cookies across trust domains to unapproved origins.

**Q8.** Does HTTPS stop an API from pushing passwords to a telemetry vendor?

*Hint:* No. Enforce field allowlists, source redaction, and destination/data authorization.

**Q9.** Why must DNS queries also be governed?

*Hint:* Subdomains can embed sensitive data/markers; DoH/DoT alter visibility.

**Q10.** Does blocking UDP/53 govern all DNS egress?

*Hint:* No. Account for TCP/53, DoH/DoT, resolver proxies, and alternate paths.

**Q11.** Why isn't a private VPC peer automatically a trusted recipient?

*Hint:* Trust depends on owner/account, IAM, data contracts, and resource identity, not RFC1918 space.

**Q12.** Can an egress NetworkPolicy inspect raw `Authorization` headers?

*Hint:* Standard L3/L4 NetworkPolicy does not perform content-aware DLP.

**Q13.** Is Kubernetes Secret base64 encoding cryptographic protection?

*Hint:* No. Base64 is plain encoding; add encryption at rest, RBAC, and runtime guards.

**Q14.** Why isn't a secret manager enough to prevent network exfiltration?

*Hint:* Once an app reads a secret, it can misuse or forward it without egress/data controls.

**Q15.** How does workload identity reduce risk vs. static shared keys?

*Hint:* Cuts static copies, narrows scope, and issues short-lived audience-bound tokens.

**Q16.** Can TLS interception proxies inspect every encrypted connection?

*Hint:* No—limited by protocols, TLS modes, pinning, mTLS, ECH, routing, and legal authority.

**Q17.** If payloads are encrypted pre-upload, can network DLP spot a private key inside?

*Hint:* Not directly; inspect/classify pre-encryption or at authorized storage boundaries.

**Q18.** Why do entropy-only DLP rules create noise?

*Hint:* Hashes, checksums, UUIDs, and ciphertext all look random.

**Q19.** How do exact-match fingerprints differ from pattern detection?

*Hint:* Fingerprints match registered values precisely; patterns catch structural formats with higher FN/FP variance.

**Q20.** Why keep raw credentials out of DLP alerts?

*Hint:* Alerts/CI/SIEM become a secondary storage/egress path expanding blast radius.

**Q21.** Is dashboard UI masking enough if raw requests sit in a data lake?

*Hint:* No. Scrub prior to export/storage and purge existing copies.

**Q22.** Proxy logs are empty while cloud NAT logs show egress bytes—what does that suggest?

*Hint:* Direct path bypass or collector outage—not automatic proof secrets sat in the payload.

**Q23.** Why verify bucket/tenant when the storage hostname is already allowlisted?

*Hint:* Shared hosts serve many accounts/tenants; resource IAM enforces ownership.

**Q24.** Are `hostNetwork` Pods always governed identically by Pod NetworkPolicy?

*Hint:* No; check CNI, host firewalls, and Pod Security semantics.

**Q25.** Does an IPv4 deny rule automatically block IPv6?

*Hint:* No; review IPv6 routes, DNS AAAA, `ipBlocks`, and firewalls separately.

**Q26.** Does an allowed `TCP/443` VPC flow prove data exfiltration?

*Hint:* No. It shows flow metadata only; correlate payload/app/resource audits.

**Q27.** Does a secret-manager read followed by an unfamiliar HTTPS flow prove a breach?

*Hint:* Strong signal for investigation/containment per risk, yet doesn't prove the secret entered that payload.

**Q28.** Why join Pod IPs with Pod UIDs by event time?

*Hint:* Recycled Pod IPs make current snapshots misattribute historical flows.

**Q29.** Upon spotting a live token in external logs, wait for misuse before rotating?

*Hint:* No for high-risk credentials; confirmed disclosure justifies prompt revocation/rotation per playbook.

**Q30.** Does rotating a token delete copies sitting in vendor logs?

*Hint:* No. Rotation kills future auth power; log retention/access/deletion require separate cleanup.

**Q31.** Why will blocking every `Authorization` header break apps?

*Hint:* It breaks valid authentication flows; enforce recipient-aware policies plus log redaction.

**Q32.** When DLP fails to parse binary payloads, report "fully scanned"?

*Hint:* No. Log the coverage gap and add source/storage validation.

**Q33.** If DR uses direct NAT bypassing the SWG, what must change?

*Hint:* Enforce security policy parity, deny direct bypasses, and negative-test DR.

**Q34.** Should read-only API tokens still be protected?

*Hint:* Yes—though less dangerous than admin tokens, they still expose sensitive records.

**Q35.** Does zero DLP alerts prove absolute safety?

*Hint:* No; weigh scan coverage ratios, false negatives, and blind spots.

**Q36.** Beyond deleting an exposed CI artifact, what else must run?

*Hint:* Revoke/rotate, audit downloads, fix producer/CI scopes, and scrub copies.

**Q37.** Should real secrets ever go to training sinks to verify detectors?

*Hint:* No. Use non-functional synthetic canary markers.

**Q38.** When default-deny breaks DNS, what is the right fix?

*Hint:* Open only the exact approved resolver/protocol/path per CNI—never all Internet.

**Q39.** How does app authorization differ from network egress allow?

*Hint:* Egress allows establish network reachability; app/data authorization decides what data a principal may transmit.

**Q40.** Minimum criteria to close a secret-exposure finding?

*Hint:* Leak path closed, credential revoked/rotated as warranted, copies/logs handled per policy, negative tests + telemetry verify restored controls, and impact assessed.

### 18.3. Simulated Log Analysis Exercise

~~~text
09:00:00Z Secret-manager: app-a reads secretRef=provider-a-key
09:01:00Z App audit: app-a prepares request to provider-a
09:01:01Z Proxy: TLS peer provider-a.example.test, response 200
09:02:00Z APM: synthetic marker found in unredacted debug field
09:02:02Z DLP: outbound to telemetry vendor, marker matched, BLOCK
09:03:00Z Cloud flow: app-b through NAT to unknown IP TCP/443, 42 KB
09:03:05Z Egress gateway: no matching request
09:03:07Z Gateway log-exporter: healthy
09:04:00Z CI scanner: synthetic credential marker in build artifact
09:05:00Z Resource audit: no unapproved object writes observed
~~~

**Tasks:**

1. Which event proves **secret manager access**, which proves **network flow**, and which shows a **payload-level marker match**?
2. Can you conclude `app-b` sent a production token to the unknown IP? Why or why not?
3. What does the DLP **BLOCK** at `09:02:02` prove, and why still check whether copies entered the collector earlier?
4. If the `09:02` marker were a live production credential, what order of containment/rotation/auditing applies?
5. Why is the missing proxy event at `09:03` an investigation signal yet insufficient alone to confirm a gateway bypass?
6. Must the CI artifact marker at `09:04` be uploaded to the Internet to test detection?
7. Why doesn't "no unapproved object writes" prove zero other API calls or disclosures occurred?
8. Propose two positive tests and three negative tests validating fixes.

**Guided answer:** `09:00` audits secret access without proving later disclosure. `09:02` shows **markers entered debug/APM pipelines** and DLP blocked one outbound flow; verify whether earlier copies reached logs pre-block. `09:03` flags a **network anomaly** lacking payload proof—audit NAT, proxy, and app logs. `09:04` demonstrates pre-publish CI detection requiring zero live uploads. Clean object-write audits never disprove **HTTPS response/body leaks or transfers to other destinations**.

## 19. Summary

- **Protecting secrets over networks starts before packet creation:** cut credential issuance, bind exact purpose, send strictly required claims to approved recipients, and redact pre-export.
- **HTTPS/TLS/mTLS protects wire transport and verifies peers per design, yet never stops apps from handing credentials to wrong destinations/tenants.** Successful TLS never implies authorized data disclosure.
- **URL queries/paths, headers/cookies, request bodies, redirects, DNS, tracing/APM, webhooks, CI artifacts, storage, and message queues** all leak secrets across trust boundaries if left unguarded.
- **Workload identity, least-privilege IAM, short-lived/audience-bound credentials, secret managers, and KMS** reduce secret sprawl; **base64 or Kubernetes encryption at rest never replaces runtime controls**.
- **Source redaction** and allowlisted structured telemetry beat dashboard masking; keep raw tokens, private keys, and customer payloads out of SIEMs and alerts.
- **DLP spans techniques:** exact fingerprints, patterns, entropy/context, classification, and behavioral analytics. No detector catches all encrypted, binary, or direct-egress flows—measure coverage and tune false positives.
- **Layer NetworkPolicy, DNS governance, cloud firewalls, SWGs/egress gateways, service meshes, and resource IAM:** L3/L4 curbs reachability, L7/recipient checks verify destinations, and payload checks guard data.
- **Private endpoints, VPC peering, and SaaS host allowlists** never authorize buckets/accounts/tenants automatically. Bind data permissions to **resources and purpose**.
- **Observability needs multi-source event-time correlation:** secret manager, app audits, CNI/VPC/DNS/proxy/DLP, CI, and resource audits. Neither does one `TCP/443` flow prove exfil, nor do zero DLP alerts prove safety.
- Upon **confirmed disclosure** of a live credential, prioritize **risk-based containment and revocation/rotation**, then audit misuse, purge log/vendor copies, fix root causes, and pass positive/negative tests.
- **End goal:** workloads hold only essential credentials, emit properly classified data strictly to authorized targets/tenants, close alternate network bypasses, and provide clear evidence to **prevent, detect, revoke, and recover** when mistakes occur.
