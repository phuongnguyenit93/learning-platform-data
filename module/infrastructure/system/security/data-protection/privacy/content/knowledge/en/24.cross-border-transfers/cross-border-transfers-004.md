# Data Traversing CDNs and Intermediary Services

## 1. Learning Objectives

After completing this lesson, you can:

1. Map the request/response path from a **browser or mobile application** through DNS, CDN, reverse proxy, WAF, API gateway, load balancer, service mesh, and origin systems.
2. Identify **personal data** that may appear in IPs, cookies, URLs, headers, bodies, logs, edge caches, HTML content, files, and anti-fraud signals, even when users do not actively enter it.
3. Distinguish **network packet transit**, **providing data to a recipient in another country**, and **cross-border processing/storage/access**, without concluding that every international network route is a “data transfer” under the same legal definition.
4. Explain why choosing an **origin in Vietnam or a designated region** does not guarantee all edge nodes, logs, support, backups, and onward processors stay in the same region.
5. Analyze **TLS termination, cache keys, cache-control, signed URLs, query strings, cookies, edge functions, geo-routing, failover, and bot management** from a privacy perspective.
6. Apply **Privacy by Design**, data minimization, purpose limitation, access control, retention periods, data subject rights, and vendor controls to intermediary points.
7. Build a **data-flow inventory**, responsibility matrix, processing region assessment, and data transfer condition check for each activity.
8. Test live flows with **synthetic data**, distinguish network-level signals from app-sent data, and inspect caches/logs/vendors/subprocessors on configuration changes.
9. Evaluate scenarios involving public CDNs, personalized pages, document uploads, mobile APIs, WAFs, analytics, edge AI, incidents, and disaster failover.

> **Key Takeaway:** “Data resides in a database in Vietnam” does not fully answer **where data traveled, who can process it, retain logs, or access it, and within what purpose scope**. CDNs and intermediary services can merely forward requests, or they can **terminate HTTPS, cache content, set cookies, process at the edge, store telemetry, and forward data to multiple downstream providers**. Analyze each processing path rather than relying on product names or storage-region labels.

**Scope and Legal Note:** This lesson belongs to the *Cross-Border Data Transfers* chapter in the `SECURITY_DATA_PROTECTION_PRIVACY` module, tied to protecting privacy across the entire personal data lifecycle—from collection purpose and data reduction to transparency, data subject rights, sharing, retention, deletion, and PIA/DPIA. The definition of “cross-border transfer,” territorial scope, controller/processor roles, assessment requirements, dossiers, safeguard mechanisms, and exceptions **vary by law, timeframe, and activity**. Descriptions of the GDPR and technical examples serve to teach analytical methods and **are not compliance conclusions for a specific service or country**.

## 2. What Is a CDN and What Does It Do with Data?

A **Content Delivery Network (CDN)** is a distributed server network aimed at bringing content or traffic processing closer to users, reducing latency and improving capacity. In many architectures, the CDN sits **between user devices and the origin** — the application’s source server.

A CDN may provide:
- **Static content caching:** public images, CSS, JavaScript, videos, fonts, public documents.
- **Reverse proxy:** receiving requests at the edge and forwarding them to the origin.
- **TLS termination:** accepting, decrypting, and potentially re-encrypting HTTPS connections.
- **WAF/bot protection:** inspecting requests, rate limiting, blocking attacks, and scoring risk.
- **Edge compute/functions:** running code, authentication, request/response transformation, and personalization.
- **Routing/failover:** selecting origins, regions, or fallback paths.
- **Compression/optimization:** altering resource format or size.
- **Observability/analytics:** generating logs, metrics, security events, and request statistics.

**Not every CDN enables all of these features**, and visibility into data depends on configuration, protocols, contracts, products, and execution locations.

### 2.1. Example Request Loading a Public Image

A browser requests `https://static.example.test/assets/logo.webp`. If the CDN already cached the public image, the edge can return it immediately without calling the origin.

Even for a public file, the edge may still receive **connecting IP, timestamp, user agent, URL, matching cookies, and network signals**. Depending on context and linkability, this data may relate to an individual.

### 2.2. Example Request for a Private Profile

A browser requests `https://app.example.test/api/learning-progress` with a session cookie. If the CDN terminates HTTPS, the request passes through the edge; depending on implementation, the edge may read headers and bodies, write logs, run WAF checks, or mis-cache the response.

**Under the same name “CDN,” risks differ sharply** between a public logo and account-specific learning progress.

## 3. Other Common Intermediary Services

| Component | Common Function | Data Potentially Processed | Points to Assess |
| --- | --- | --- | --- |
| **DNS resolver/authoritative DNS** | Domain resolution | Queried domain, IP, or network info depending on system | Metadata recipient, locations, logs, DNS policy |
| **CDN edge** | Cache and proxy requests | IP, URL, headers, cookies, response body when proxying | Cache, TLS, processing regions, logs |
| **Reverse proxy** | Routing, load balancing, filtering | Headers, body if decrypted, identity/tenant | Logging, auth, and data scope |
| **WAF/bot service** | Inspect/block traffic | Inspected payloads, IP, fingerprint, or security signals | Anti-abuse purpose, profiling, retention |
| **Load balancer** | Backend selection | IP, port, connection, headers if layer 7 | TLS termination, access logs |
| **API gateway** | Auth, rate limit, schema, routing | Tokens, request/response metadata, sometimes body | Do not log secrets; scope by purpose |
| **Service mesh/sidecar** | Service-to-service comms | Service identity, mTLS, traffic metadata | Tracing, egress, certificates/logs |
| **Cloud ingress/egress proxy** | Control inbound/outbound connections | Destination, request metadata, data if inspected | Recipients, logs, and regions |
| **Object-store front end** | File serving/download | Object key, metadata, URL, and file | Signed URLs, ACLs, caching, retention |
| **Message broker/queue** | Store and forward events | Event payloads, metadata, retry/DLQ | Storage location, replication, and delayed processing |
| **Observability/SIEM** | Logs, traces, and security telemetry | IP, user ID, stack trace, error payloads | Secondary data and providers |
| **Edge function/worker** | Processing at the edge | Any field the code is permitted to access | Purpose, code, region, and outbound calls |
| **Third-party script/SDK** | Analytics, chat, ads | Browser/app events, identifiers, IP | Direct transmission, independent purposes, recipients |

### 3.1. “Intermediary Service” Is Not a Single Legal Role

A DNS service, CDN vendor, WAF provider, or logging service can hold different roles for **separate activities**. Service category names do not automatically determine whether they are processors, independent controllers, or recipients under a legal framework.

### 3.2. Having an Intermediary Does Not Mean the Vendor Stored Content

A network-layer router may forward packets without application-layer capability to read content. Conversely, a TLS-terminating reverse proxy can read plaintext requests. Separate **physical transit**, **access capability**, and **actual processing activities**.

## 4. Overall Flow Diagram: From Device to Origin

```mermaid
flowchart TD
    U["Web/mobile user"] --> DNS["DNS and network routing"]
    U --> EDGE["CDN edge / reverse proxy"]
    DNS -. "Routing / lookup info" .-> EDGE
    EDGE --> WAF["WAF, bot rules, edge functions"]
    WAF --> GATE["API gateway / load balancer"]
    GATE --> ORIGIN["Origin / business application"]
    ORIGIN --> DB["Database / object storage"]
    EDGE --> ECACHE["Edge cache / temporary store"]
    EDGE --> ELOG["CDN access + security logs"]
    WAF --> TLOG["WAF events / bot telemetry"]
    GATE --> ALOG["Gateway/trace logs"]
    ELOG --> OBS["Monitoring / SIEM / subprocessor"]
    TLOG --> OBS
    ALOG --> OBS
    ORIGIN --> THIRD["Email / analytics / AI / other vendors"]
    P["Purpose, processing conditions, and data flow"] -.-> EDGE
    P -.-> WAF
    P -.-> ORIGIN
    P -.-> OBS
```

**Note:** DNS does not necessarily pass application data through the CDN node itself in the way drawn; dashed lines illustrate lookup/routing relationships. The diagram intentionally separates **data plane** (request/response), **cache**, and **telemetry/logs** because each path may have **different recipients, processing regions, retention, and access permissions**.

## 5. What Data Can Traverse a CDN?

### 5.1. HTTP(S) Inputs

A request may carry:

| Location | Examples | Privacy Risk |
| --- | --- | --- |
| **Connecting IP** | Address from device or NAT network | Can link to an individual or approximate location |
| **URL path** | `/users/USER-42/progress` | Identifier in path |
| **Query string** | `?email=student@example.test` | Easily leaks into logs, cache keys, referrers, analytics |
| **Request headers** | User-Agent, Accept-Language, Authorization | Identifying metadata, tokens/secrets |
| **Cookies** | Session cookie, preference ID | Can link sessions and behavior |
| **Request body** | Profiles, submissions, uploaded files | Potentially sensitive data, third parties |
| **TLS connection info** | SNI when present, TLS version, certificate | Service/connection metadata; visibility varies |
| **WAF-generated signals** | Rule matches, bot scores, fingerprints | Can correlate and profile user behavior |

**Do not assert that all fields above are always logged or always seen in plaintext.** Verify based on TLS termination method, protocols, configs, and logging policies.

### 5.2. HTTP Outputs

Responses may contain:
- User profile HTML.
- Learning progress or test score JSON.
- Personal PDFs, images, or videos.
- `Set-Cookie` and session tokens.
- CORS, cache, auth, and routing headers.
- Error messages accidentally exposing PII.
- Personalized content by language, account, group, or tenant.

When a CDN caches **responses**, the risk lies not only in receiving requests but also in **copies of returned data** held at the edge.

### 5.3. Data Generated at Intermediaries

CDNs/WAFs can generate **additional data**:
- Request IDs, edge location codes.
- Bot/risk scores, threat signatures.
- Timestamps, byte counts, latency.
- Normalized client IPs, inferred geolocation info.
- Access events, errors, retries, blocked actions.
- Statistics or groupings by cookie/device.

This is not merely harmless “infrastructure data”: if linkable to a person, it may constitute **personal data/derived data** requiring governance.

## 6. Distinguishing Network Transit, Foreign Storage, and Legal “Transfer”

There are three layers to examine **independently**:

1. **Network transit:** Packets traverse network paths, potentially across countries, routers, or transit carriers.
2. **Processing/storage/access:** An organization/provider in a region receives, reads, writes, caches, analyzes, or is permitted to access data.
3. **Legal cross-border transfer:** An activity meeting the definition/criteria of transferring data outside scope under **specific laws**.

### 6.1. Do Not Turn Packet Routes into Automatic Legal Conclusions

The Internet routes dynamically; packets may pass through systems located in other countries unseen by users. That alone **is not automatically enough to conclude** an “international data transfer” occurred under every legal mechanism.

For example, in the GDPR system, European authority guidance considers **specific criteria** regarding an exporter subject to GDPR, making data available/accessible to another party, and an importer in a third country/international organisation. Merely packets traversing a router in another country **cannot substitute for that analysis**.

### 6.2. Do Not Call a Foreign CDN “Mere Transit” If It Actually Processes Data

When a CDN terminates TLS, logs IPs, caches content, or allows foreign staff access, **actual processing activities and data reception points** exist. Assess them under applicable law; do not use the “transit” label to obscure them.

### 6.3. One Provider Can Have Both Domestic and International Flows

For example, origin is in Vietnam, but:
- Users are abroad and hit an edge near them.
- Security logs are centralized in a foreign hub.
- Support contractors can view request metadata remotely.
- Backups/DR sit in another region.
- A subprocessor analyzes bot scores.
- Failover switches to a secondary origin.

**Origin location is only one parameter**, not a complete map.

## 7. “Data Transfer” Under GDPR: Conceptual Analysis Framework

GDPR regulates **transfers of personal data to third countries or international organisations**, typically examined under Chapter V when conditions apply. To learn accurately, separate:

- **Processing object:** is there personal data in context and within territorial scope?
- **Exporter/importer roles:** who makes data available to whom?
- **Legal relationship and location:** are there two distinct entities, or internal storage/transfer within one entity?
- **Transfer mechanism:** if Chapter V applies, a suitable basis/mechanism is required.
- **Other obligations:** security, transparency, legal basis for processing, processor contracts, data subject rights, and accountability.

### 7.1. Screening Questions per EU Guidance

In relevant guidance, analysis typically checks whether:
1. The **exporter** is a controller/processor for an activity subject to GDPR.
2. The exporter **discloses or makes data available** to another controller/processor.
3. The **importer** is in a third country or is an international organisation under relevant criteria.

This is a **starting tool**, not an automatic legal validation—especially with remote employees, intra-group companies, multi-region system access, or services provided directly to individuals.

### 7.2. Common Tools When Chapter V Applies

Concepts may include:
- **Adequacy decisions** where applicable to specific countries/entities and scopes.
- **Appropriate safeguards** such as applicable types of **Standard Contractual Clauses (SCCs)** or **Binding Corporate Rules (BCRs)** when respective conditions are met.
- **Assessing transfer circumstances**, including destination laws/practices and supplementary measures where needed under the applicable framework.
- **Derogations** in limited situations and conditions per regulations.

**Important:** Signing SCCs does not prove all risks are resolved; check the right module, parties, data, destination laws, practical measures, and other requirements. Do not assume SCCs apply to every non-EU legal regime.

### 7.3. Being Located in the EU Does Not Fully Answer Where Recipients Are

A service with EU servers where staff or other vendors access from outside the EU may raise separate questions regarding disclosure, access, and safeguards. Examine **receiving entities and access mechanisms** per specific activity, not just datacenter addresses.

## 8. For Vietnam and Other Regions: Verify the Effective Regime

Services in Vietnam or serving Vietnamese users must check regulations **effective at the time of processing** regarding:
- Scope of application and personal data definitions.
- Classification of data controllers/processors or equivalent roles.
- Conditions/procedures for cross-border personal data transfers where applicable.
- Responsibilities for notification, record retention, impact assessments, or filings with competent authorities when required.
- Sensitive data, children, or specially regulated groups.
- Requirements regarding security, storage, sectoral data, and contracts.
- Mechanisms for individual rights, incident handling, and recipient limits.

### 8.1. Do Not Use One Sentence to Conclude All CDNs Are “Allowed” or “Forbidden” Internationally

Law may examine:
- **Who** transfers the data.
- **Which entity** receives or accesses it.
- **Data categories** and sensitivity.
- **Where processing** takes place.
- **Purposes, evidence, and procedures**.
- **Specific exceptions/conditions** if any.

Thus no `region=VN` or `CDN=global` config alone proves all obligations are met. **Do not infer current law from outdated knowledge, old decree names, or vendor answers**; verify effective texts and scope before signing/deploying.

### 8.2. Multiple Laws May Apply Concurrently

An app with users, hiring organizations, and providers in multiple countries may fall under **multiple legal regimes simultaneously**. Do not assume “picking the origin’s law” lets you ignore all others.

## 9. Comparison Table of Three Flow Types

| Scenario | Data/Path | Legal-Technical Questions |
| --- | --- | --- |
| Packets traverse international routers | Network-layer transit, not necessarily a new application recipient | Does a transfer arise under applicable definitions, or merely routing? |
| Foreign CDN terminates TLS | Receives plaintext requests; may create logs/caches | Roles, processing locations, transfer conditions, data in logs, subprocessors? |
| Domestic CDN, centralized international logs | Two processing paths in different regions | What separate processing/transfer flow are the logs? |
| Domestic CDN, foreign support staff view logs | Remote access to data/metadata | Who receives, what permissions, contract, and transfer assessment? |
| Public static assets via global CDN | Public content, yet request metadata relates to people | Are there IPs/cookies/analytics/bot telemetry, and where retained? |
| Account data API via foreign reverse proxy | Cookies, tokens, headers, personal payloads | Can fields be reduced, origin kept regional, proxy features restricted? |
| Failover to international region | Data/traffic routed during outage | Prior assessment and blocking mechanism when conditions unmet? |
| Mobile app calls API via VPN/proxy | Intermediary may see metadata or content depending on TLS | Who manages proxy, purpose, logs, and permissions? |

### 9.1. Why Does “Nothing Stored” Not Conclude “No Processing”?

A service can **receive, read, analyze requests, or forward onward** without writing to a long-term database. In some legal frameworks, “processing” is broader than storage. Yet this also **does not automatically make it a legal cross-border transfer**; specific conditions still need analysis.

## 10. TLS Termination: Who Can See Content?

### 10.1. Basic Model

```mermaid
flowchart LR
    A["Browser / mobile"] -->|"HTTPS #1"| B["CDN edge / TLS termination"]
    B -->|"HTTPS #2 or mTLS"| C["Origin / backend"]
    B -. "May process request in plaintext" .-> D["WAF / routing / edge code"]
    D -.-> E["Logging / telemetry"]
```

In a TLS-terminating CDN model, the two TLS sessions are protected separately. Content **may exist in plaintext momentarily during edge processing**, depending on features/configuration.

### 10.2. HTTPS Does Not Mean “Only Origin Can Read”

A browser showing a secure connection icon proves properties of the client-edge channel, not the absence of a reverse proxy/CDN termination. Check **TLS termination points, vendor permissions, processing locations, and logging**.

### 10.3. End-to-End Encryption Is a Separate Property

If an app **encrypts payloads before sending** such that the CDN lacks decryption keys, the edge may see only ciphertext for that payload portion. However:
- IP, URL/host, timestamp, length, certain headers, and traffic metadata may still be exposed.
- Certain WAF/caching/optimization functions may not operate on ciphertext.
- Key management and decryption endpoints require assessment.
- Encryption does not eliminate personal data or transfer obligations.

### 10.4. Connections to Origin Must Be Protected

If browser→CDN uses HTTPS but CDN→origin uses an inadequately protected protocol, data can be exposed on the second leg. Verify **origin TLS policies, certificate validation, mTLS where suitable, and failure behavior**.

### 10.5. Who Manages Keys and Certificates?

A CDN holding a certificate serving the enterprise’s domain does not prove all secrets, private keys, or access rights are secure. Check:
- How certificates are issued/rotated.
- Permissions to alter domain/TLS configs.
- Key management and supported HSM/mechanisms.
- Logs and actions of vendor admins.
- Revocation process upon leaving the CDN.

## 11. Caching: Risk of Exposing Personal Data via Edge Copies

CDNs store copies to accelerate delivery, yet **misconfigured caching** can expose data across users or tenants.

### 11.1. Very Serious Bug Example

- User A calls `GET /api/my-progress` with an auth cookie.
- Origin returns A’s progress JSON.
- CDN caches response keyed **solely by URL**, ignoring identity.
- User B calls the same path.
- Edge serves **A’s cached copy** to B.

This is not merely a performance issue—it can cause a **personal data disclosure**.

### 11.2. Cache Keys Are a Data Policy

A cache key may depend on:
- Host/path/query.
- Specific headers.
- Cookie/authorization context.
- Tenant or geographic partitioning.
- Response Vary rules.
- Per-route caching configs.

Omitting **necessary user discriminators** risks cross-exposure. Putting **full tokens/cookies into cache keys/logs** creates secondary sensitive data. Design per function and product capabilities.

### 11.3. Headers Alone Do Not Guarantee the Whole System

`Cache-Control: private, no-store` on personalized content is an important signal, yet you must **test CDN and proxy configurations**. A “cache everything” setting or rule override can yield unintended behavior.

### 11.4. Classifying Content Types

| Content Type | Reference Design Recommendation |
| --- | --- |
| Public CSS/JS/images with no identifiers | Cacheable after verifying source and metadata |
| Public marketing pages | Controlled caching; omit unnecessary session personalization |
| Personalized course pages | Consider no shared cache or tight scoping |
| Profile/progress/grade APIs | Typically avoid shared edge caching; use no-store and test |
| HTML containing CSRF tokens or session secrets | Must not use shared public caching |
| Learner PDFs/receipts | Authorization and expiry; no public caching |
| Private avatars/images | Do not infer public from file extension; enforce owner/scope |
| Content with children’s/sensitive data | Apply strict controls; consider blocking caching |

**Practical rule:** Only publicly cache content verified **public for everyone** and tested against contextual mixing of personal data.

## 12. TTL, Purge, and CDN Copy Lifecycle

### 12.1. TTL Is Not the Only Retention Limit

Edge cache `Time to Live (TTL)` controls how long cached objects may be served under rules, yet:
- There may be **stale-while-revalidate** or stale-if-error.
- Copies may exist across multiple edges/regions.
- There may be tiered caching or origin shields.
- Browsers or service workers cache outside the CDN.
- Downloaded files exist on user and vendor devices.
- Logs/observability retain data longer than TTL.

You cannot use “cache TTL = 300 seconds” to claim **all personal data is deleted after 300 seconds**.

### 12.2. Purge Does Not Mean Deleting All Data Types

A CDN may support purging by URL, tag, prefix, or key, yet purge commands:
- Must target all object/variant keys accurately.
- May have propagation latency.
- Do not delete request logs.
- Do not delete backups, support exports, or user-downloaded copies.
- Cannot revoke content in browser caches beyond direct control.

### 12.3. Distinguish Five States

1. Purge request created.
2. Vendor accepted request.
3. Purge executed across expected scope.
4. **Verified stale objects are no longer served** from edges.
5. Other copy layers evaluated/handled per retention and rights.

Do not mark “completely deleted” just because the purge API returned success.

### 12.4. Cache Invalidation When Permissions Change

When a previously accessible resource is restricted/deleted:
- Stop issuing new URLs/tokens.
- Update origin permissions.
- Purge relevant caches.
- Check remaining validity of old signed URLs and CDN tokens.
- Reconcile browser/proxy caches where relevant.
- Handle backups/logs/vendors per policy.

**Do not use purge as a substitute for authorization** on subsequent requests.

## 13. URLs and Query Strings Easily Leak Data

### 13.1. Example to Avoid

```http
GET /download?email=student@example.test&diagnosis=private-note
Host: app.example.test
```

URLs can appear in:
- Browser history.
- CDN/WAF/reverse proxy logs.
- Origin access logs.
- Analytics and monitoring.
- Referer headers where browser/policy allows.
- Screenshots, chats, or emails when sharing links.

**HTTPS encryption in transit does not stop URLs from being visible to authorized endpoints and logs.**

### 13.2. Do Not Turn Signed URLs into Unlimited Public URLs

Signed URLs can grant download access for a set duration/scope. However:
- A URL is a **bearer capability** if anyone holding the link can use it within token scope.
- If leaked in logs or referrers, others can download before expiry.
- Links may be shared outside intended recipients.
- Expiry does not delete already-downloaded files.
- Caching and resource signing/authorization must be assessed.

**Do not log full signed URLs or secret signatures by default** unless necessary.

### 13.3. Risk Reduction Solutions

- Keep sensitive data out of paths/queries.
- Use appropriate API request bodies while still controlling body logs and recipients.
- For private downloads, use server-side authorization, short-lived scoped tokens, and matching cache policies.
- Restrict referrer policies where applicable.
- Strip query params before analytics/observability.
- Log only route templates or query field names rather than values when sufficient.

## 14. Cookies, Headers, and Client Metadata at the Edge

### 14.1. Cookies Can Expose More Than Expected

When users call a domain fronted by a CDN, matching cookies may be sent to the edge. If the CDN needs cookies for routing or auth, know **which cookies are needed, whether they are logged, and whether they are forwarded to origin**.

### 14.2. High-Risk Headers

| Header/Metadata | Risk | Control |
| --- | --- | --- |
| `Authorization` | Credentials or bearer tokens | Do not log/expose beyond purpose; protect transit |
| `Cookie` | Sessions, tracking IDs | Forward only needed; do not log raw values |
| `X-Forwarded-For` / client IP | Origin IP, proxy chain | Trust proxy chain; minimize logs where suitable |
| `Referer` | May hold sensitive URLs | Restrict sharing, sanitize URLs |
| `User-Agent` | Device/browser metadata | Keep only for necessary operations |
| `Accept-Language` | Preferred language | Do not profile beyond purpose |
| Custom identity headers | Tenant ID, subject ID, role | Do not trust self-asserted headers; avoid forwarding unnecessarily |

### 14.3. Trusted Proxy Chain

Origin may inspect `X-Forwarded-For` or equivalent headers for client IP behind proxies. However, **clients can spoof headers** without a trust boundary. Backends should trust client-IP/identity headers only when validated and normalized by **trusted proxies**.

### 14.4. CORS Is Not Authorization

CORS is a browser mechanism governing cross-origin resource access; it **is not proof an API is protected from all callers**. CDNs must pair with real authn/authz.

## 15. WAF, Bot Management, and Profiling at the Edge

WAFs and bot protection may additionally generate:
- Request rule matches.
- Risk scores, fingerprints, device/browser attributes.
- IP reputation or geo signals.
- Access frequency, behavioral patterns.
- Captcha/challenge events.
- Security telemetry shared across systems/vendors per service terms.

### 15.1. Security Purposes Must Be Bounded

An organization may need anti-abuse signals, yet **must not assume every form of fingerprinting, behavioral linking, or repurposing for ads** is allowed simply because a feature carries the word “security.”

Define:
- Exact types of signals generated.
- Who can link them to individuals.
- Specific attack-prevention purpose.
- Retention or sharing with any subprocessors.
- Duration and real reduction/anonymization capability.
- Consequences for users falsely flagged as bots.
- Reasonable appeals/access recovery path.

### 15.2. Challenges May Use Different Providers

A WAF enabling challenges/CAPTCHAs may load scripts/assets from a third party, generating **extra requests and recipients**. Network-test both normal paths and **challenged paths**.

### 15.3. Security Data Can Contain Sensitive Data

If a WAF logs full request bodies of health forms or file uploads, the security pipeline becomes a **recipient of sensitive data** outside business systems. Source-side data reduction and proper redaction policies are essential.

## 16. Edge Functions and Edge Data Processing

### 16.1. Edge Compute Is No Longer “Just Serving Images”

Edge functions can:
- Read cookies/JWTs.
- Branch by tenant, country, or feature.
- Modify/write HTML responses.
- Call external APIs.
- Perform auth/authorization.
- Generate and store events.
- Access key-value stores, object storage, or distributed databases.
- Run analytics code or AI inference.

This raises questions of **where code executes**, what data enters the runtime, and where logs and network egress go.

### 16.2. Be Careful with Geolocation and Personalization

If the edge classifies location from IP to pick a language, a coarse value may suffice. Do not store **precise coordinates, access histories, and persistent IDs** by default just to select a language.

### 16.3. Edge Service Token Permissions

Edge code may hold tokens to call origins or vendors. If a token grants read access to the whole data lake, an edge flaw can bypass app limits. Require:
- Tokens scoped by function, environment, and region.
- No hardcoded secrets in client JS.
- No logging tokens or auth headers.
- Rotation, TTL, and revocation procedures.
- Outbound destination limits.
- Separation of CDN rule-management permissions from source data permissions.

### 16.4. Edge AI/RAG

If an edge calls an AI API with learner profile contents, it adds **a processing party/data flow** potentially in another region. Prompts, outputs, logs, model reuse, and derived data require assessment—not just inference speed.

## 17. DNS, Anycast, and Geolocation: Why Country Maps Are Not Simple

### 17.1. DNS Resolves Domains, Not the Entire Data Path

DNS resolvers receive queried domains and connection metadata. Authoritative DNS sees queries from recursive resolvers and certain configured signals; **it does not automatically see the exact end-user IP in every case**.

### 17.2. Anycast Can Place a Service IP Across Multiple Points

With anycast, the same service IP may be advertised from many locations and networks route dynamically. Thus:
- A fixed IP **does not prove** requests always go to one country.
- IP geolocation is not necessarily the real processing location.
- Selected edges can shift with network or config changes.
- Origin can still sit in a different region from the edge.

### 17.3. Do Not Infer Legal Locations Solely from Traceroute

Traceroute and network probes illuminate certain hops, yet:
- Network nodes may not respond.
- IP geolocation can be inaccurate.
- Paths may be asymmetric.
- TLS content handling does not appear in traceroute.
- Routing changes over time.
- Services may process logs/backups at locations not on the measured path.

**Network measurements are limited technical evidence**, not substitutes for recipient, contractual, and configuration processing maps.

## 18. Regional Edge, Origin, and Data Residency

### 18.1. Three Concepts

- **Origin region:** where primary backend/DB or object storage runs.
- **Edge serving region:** where CDN directly receives/serves requests.
- **Data processing footprint:** everywhere data is received, processed, logged, stored, backed up, or accessible.

### 18.2. Regional Service Options Must Be Verified

A service may advertise regional CDN support, yet verify:
- Which request types are actually region-restricted?
- Does it cover **WAF, bot, edge functions**?
- Does it cover **logs, analytics, support access, and subprocessors**?
- Is data processed differently when the region is unavailable?
- On failure, does it fail-open to global edges or fail-closed?
- Are contractual/config restrictions applied across all accounts/envs?
- Is there live test evidence of traffic and regions?

### 18.3. Many Privacy Issues Persist Even with Domestic Processing

A CDN operating entirely within one country can still:
- Mis-cache user A’s data for B.
- Log raw tokens/PII.
- Allow support staff to view data out of purpose.
- Retain logs past limits.
- Send data to inappropriate marketing vendors.

**Data residency is one dimension of privacy, not complete privacy.**

## 19. Mapping Data by Activity, Not Just by Infrastructure

A useful CDN data map should have **separate processing rows**:

| Activity | Input Data | Processor/Recipient | Location/Access Mode | Required Evidence |
| --- | --- | --- | --- | --- |
| Serving public images | Assets and request metadata | CDN edge | Serving edge + logs | Cache/region configs, request samples |
| Proxying login API | IP, cookies, auth metadata | CDN/reverse proxy and origin | TLS termination/route | TLS config, header logging policy |
| WAF bot screening | IP, patterns, security signals | WAF provider, subprocessors | Edge + telemetry | Purpose/retention/roles |
| Caching responses | HTTP responses/headers | Edge cache, tiered cache | Multi-layer cache regions | Cache keys/rules, purge tests |
| Edge personalization | Cookies, locale, account context | Edge runtime/API | Execution region and egress | Code, secrets, outbound mapping |
| Access logging | Request metadata, errors | CDN logs/observability | Log storage and support | Schemas, access, retention |
| Failover | Requests and potentially recovery data | Secondary origin/vendor | Backup regions | DR plan and legal assessment |
| Support investigation | Logs, snapshots, configurations | Vendor staff | Remote access locations | JIT, tickets, audits, contracts |

### 19.1. Maintain Data Lineage

```mermaid
flowchart LR
    A["Browser / mobile"] --> B["CDN / WAF"]
    B --> C["Origin API"]
    C --> D["Database"]
    B --> E["Cache"]
    B --> F["Edge / WAF logs"]
    F --> G["SIEM / analytics"]
    G --> H["Vendor support / subprocessor"]
    C --> I["Queue / external processor"]
    P["Data lineage + purpose + region"] -.-> B
    P -.-> E
    P -.-> G
    P -.-> I
```

### 19.2. One URL Generates Multiple Copies

`/api/profile` may create:
- Request received by edge.
- WAF event.
- Reverse proxy/access log.
- Edge-cached response.
- Application trace.
- API analytics.
- Error dump.
- Browser/service worker cache.
- Ticket logs if an incident occurs.

Do not record “data stays only in source database” while these layers remain active.

## 20. Designing with Privacy by Design at the Intermediary Layer

When designing a CDN or reverse proxy, start by asking **“what does this intermediary actually need to see and retain?”** instead of leaving all available capabilities on by default.

### 20.1. Data Reduction Layers

1. **Do not transmit if unnecessary:** For public static images, avoid attaching account cookies or learner info to requests if architecture permits.
2. **Minimize inputs:** Keep emails, ID numbers, health content, and tokens out of URLs.
3. **Limit readability:** Consider passthrough/app-layer encryption or separating sensitive flows from edge processing where functionality allows.
4. **Minimize edge data:** Do not log bodies, cookies/Authorization, or query values unnecessarily.
5. **Minimize storage:** Cache only permitted content, limit TTLs, and control purges.
6. **Minimize recipients:** Disable unneeded auxiliary features/SDKs/vendors; restrict egress and subprocessors.
7. **Minimize linkability:** Avoid stable IDs or cross-purpose fingerprints if unnecessary/unmet.
8. **Minimize duration:** Separate retention for caches, access logs, bot events, WAF samples, backups, and tickets.
9. **Minimize access scope:** PAM/JIT, RBAC, tenant isolation for admin/support.
10. **Verify:** Test requests/responses and live configurations before release.

### 20.2. Four Questions to Embed in Design

- **Which content needs CDN speed, and which can stay with origin?**
- **Can public domains/routes be separated from account data domains/routes?**
- **What info does a security feature need to protect, and how much excess is it collecting?**
- **Why must data/logs go to this region or vendor instead of a less intrusive option?**

### 20.3. Privacy by Default Does Not Mean Disabling Security

Do not strip out WAFs, rate limiting, or TLS just because they process data. Instead, **select signals sufficient for protection**, appropriate durations, access policies, and recipient governance.

## 21. Architectural Option: Separating Public Assets from Personal Data

One way to shrink the risk surface is **splitting flows by data category**.

### 21.1. Illustrative Architecture

```mermaid
flowchart TD
    U["Web/mobile"] --> R{"Resource type?"}
    R -- "Public assets" --> STATIC["static.example.test"]
    R -- "Private API/HTML" --> PRIVATE["api.example.test"]
    STATIC --> C1["Controlled CDN cache"]
    C1 --> O1["Public object origin"]
    PRIVATE --> P1["Scoped reverse proxy/WAF"]
    P1 --> O2["App origin: auth + policy"]
    O2 --> DB["Personal data"]
    C1 --> L1["Minimal CDN metadata logging"]
    P1 --> L2["Minimal private API telemetry"]
    C["Data categories + approved regions"] -.-> C1
    C -.-> P1
```

**A separate domain does not guarantee zero personal data**: static requests still carry IPs, UAs, and can carry cookies if domain/path settings are poor. Splitting domains simply reduces **credential leakage and cache mix-ups** when implemented properly.

### 21.2. Decisions to Document Clearly

| Decision | Verification Condition |
| --- | --- |
| `static.example.test` needs no session cookie | Cookie scope reviewed, real requests tested |
| Only public assets use shared cache | Clear publishing inventory/criteria exist |
| Private APIs do not public-cache | CDN rules and headers tested across edges |
| WAF logs exclude sensitive form bodies | Feature configs and log tests |
| Edge AI disabled on private flows by default | Workload allowlist and purpose |
| CDN does not route to unassessed regions | Routing rules, failover tests |
| Telemetry paths have separate retention | Contracts, log configs, evidence |

## 22. Caching Rules for Personalized Pages

### 22.1. Cautious Defaults for Personal Responses

For HTML/JSON containing profiles, scores, support status, or sensitive data, consider response policies like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Authorization, Cookie
```

**Limitation:** This is an **example header set**, not a universal safety guarantee for every CDN. `Vary` may not be honored as expected by edges/CDNs if overrides or different cache keys apply. `no-store` expresses a directive not to store in compliant caches, yet **live testing** across browsers, CDNs, and reverse proxies is mandatory.

### 22.2. Do Not Use `Vary: Cookie` as a Substitute for Access Control

Using full cookies as cache keys creates proliferation of copies and sensitive metadata, yet missing other fields or misused cookies still risks leaks. For sensitive APIs, **no shared cache** is usually simpler without specific secure design grounds.

### 22.3. Watch Out for Misconfigurations

- A `cache everything` rule misapplied to `/api/*`.
- CDN ignoring origin `Cache-Control`.
- `Set-Cookie` responses cached/served to other users.
- Same URL serving data by `Authorization` header while cache key ignores it.
- Cache bypassed unauthenticated, yet another path serves cached content pre-auth.
- 302/redirect or error pages containing identifiers getting cached.
- Tiered caches existing outside expected regions.

### 22.4. Cross-User Testing Is Mandatory for Personal Content

Use **two synthetic accounts A/B and two synthetic tenants**, call the same routes, alternate cache hit/miss states, log out, and repeat. Every response must filter accurately by **user, tenant, relationship, and purpose**, whether edge hit or origin fetch.

## 23. JavaScript Example: API Returning Exact Fields and Disallowing Shared Cache

Illustrative snippet for an Express-style server:

```javascript
function sendLearnerProgress(req, res, progressStore) {
  const actor = req.trustedIdentity; // from trusted authentication middleware
  const resource = req.trustedResource; // scope-checked object

  // Never trust user_id, role, or tenant from query params as proof of authority.
  if (!actor?.authenticated || !resource?.subjectRef) {
    return res.status(401).json({ error: "UNAUTHORIZED" });
  }

  if (!actor.allowedSubjectRefs?.includes(resource.subjectRef) ||
      actor.tenantRef !== resource.tenantRef) {
    return res.status(403).json({ error: "OUT_OF_SCOPE" });
  }

  res.setHeader("Cache-Control", "private, no-store");
  res.setHeader("Pragma", "no-cache"); // legacy client support, does not replace no-store
  res.setHeader("Vary", "Authorization, Cookie");

  const record = progressStore.readScoped({
    tenantRef: resource.tenantRef,
    subjectRef: resource.subjectRef
  });

  if (!record) return res.status(404).json({ error: "NOT_FOUND" });

  // DTO contains only fields required for the task.
  return res.json({
    course_ref: record.courseRef,
    completed_lessons: record.completedLessons,
    updated_at: record.updatedAt
  });
}
```

### 23.1. What the Code Does Not Solve Automatically

- Middleware must verify **processing conditions/privacy restrictions** where applicable.
- Genuine role/relation/purpose checks are needed, never client-supplied.
- In-memory `allowedSubjectRefs` may go stale; control caching and evaluation timing.
- `progressStore` must protect data and prevent SQL injection/IDOR.
- Omitting email from response does not mean IPs/logs are anonymous.
- Verify the CDN **honors no-store** without rule overrides.
- Apply traffic metering, rate limiting, auditing, and control other export paths.
- Snippet is not a production-ready recommendation without security testing.

### 23.2. Do Not Debug-Log Full Responses

If `res.json` contains personal data, middleware logging raw response bodies for observability creates **copies in another log region** even when the CDN does not cache.

## 24. Path and Processing Region Allowlist Rules

An operational policy specification usable for alignment across product, privacy, security, networking, and data engineering.

```yaml
data_route_id: LEARNER_ACCOUNT_PRIVATE_API
version: 3
owner: learning_platform_team
purpose_ref: ACCOUNT_AND_PROGRESS_DELIVERY
data_classification: personal_data
client_route: "/api/private/*"
origin_ref: learning_api_origin
controls:
  require_https: true
  origin_tls_validation: required
  public_edge_cache: disabled
  edge_request_body_logging: disabled
  edge_response_body_logging: disabled
  raw_cookie_logging: disabled
  authorization_header_logging: disabled
  request_query_value_logging: disabled
  waf_enabled: true
  sensitive_form_sampling: disabled
  edge_ai_processing: disabled
routing:
  allowed_edge_regions:
    - region_subject_to_review
  failover_action_if_unapproved_region: block_affected_flow
  allowed_origin_refs:
    - learning_api_origin
telemetry:
  fields:
    - request_ref
    - route_template
    - action_result
    - response_status
    - latency_bucket
  retention_ref: APPROVED_EDGE_LOG_RETENTION
governance:
  vendor_role_assessment_ref: CDN_ROLE_ASSESSMENT_V3
  transfer_assessment_ref: TRANSFER_ASSESSMENT_V3
  subprocessor_review_ref: EDGE_SUBPROCESSOR_REVIEW
  privacy_notice_ref: PRIVACY_NOTICE_REVIEW
  tested_with_synthetic_data: false
  approved_for_live_data: false
```

**This is conceptual explanatory YAML**, not real CDN configuration syntax. `allowed_edge_regions` contains a placeholder name, and `tested_with_synthetic_data: false` and `approved_for_live_data: false` indicate **conditions are not yet met to enable real data flows**. Writing `disabled` does not mean the CDN product actually turned the feature off — verify via configurations, vendor documentation, and tests.

### 24.1. Why Separate Privacy Policy from Engine Config?

- Some CDNs lack direct flags matching every YAML field.
- Legal conditions cannot always be encoded into one rule.
- Providers have default features outside endpoints.
- Support access or subprocessors typically sit outside ingress files.
- Accountable **owners and verification evidence** must be tracked, not just a descriptive file.

## 25. Request/Response Logs and Secondary Personal Data

### 25.1. “Just HTTP Logs” Does Not Mean Zero Personal Data

Logs may contain:
- Client IP, timestamp, user agent.
- Paths/queries with account IDs or sensitive content.
- Cookies or tokens if misconfigured.
- WAF request samples, blocked payloads.
- `Set-Cookie`/response headers.
- Referrers and source URLs.
- Device/session IDs, correlation IDs linkable to accounts.
- Risk/fingerprint events.
- Support personnel or admin access metadata.

### 25.2. Log Samples Should Favor Metadata

Instead of:

```json
{
  "url": "/api/lesson?email=person@example.test&health=private",
  "authorization": "Bearer secret-example",
  "cookie": "session=secret-example",
  "request_body": {"health_notes": "private"},
  "response_body": {"score": 100}
}
```

Use a data-minimized event:

```json
{
  "event_name": "edge_request_result",
  "request_ref": "REQ-TEST-042",
  "route_template": "/api/lesson",
  "processing_activity_ref": "LEARNING_PROGRESS_READ",
  "edge_region_ref": "REGION-EXAMPLE-A",
  "cache_outcome": "BYPASS",
  "waf_action": "ALLOW",
  "http_status": 200,
  "latency_bucket_ms": "100-250",
  "policy_version": "edge-privacy-v3"
}
```

These records are synthetic. `request_ref` can link to a profile in another system, so this log **must not automatically be treated as anonymized**.

### 25.3. Redaction Must Happen Before Logs Are Transferred

Deleting tokens from a dashboard after data reaches the logging provider **does not delete** copies in ingest, queues, backups, or support tools. Earlier controls are:
- Avoid generating raw logs unnecessarily.
- Separate route templates from query values.
- Use attribute allowlists.
- Mask/strip credentials and form contents.
- Limit raw request sampling.
- Inspect logs in destination systems using synthetic data.

## 26. Retention Limits for CDN, WAF, and Observability

**Retention** is not only for the origin database. A data map must define retention criteria for:

| Item | Why It Exists | Must Limit |
| --- | --- | --- |
| Public edge cache | Accelerate public assets | TTL, purge, variants, tiered caches |
| Private temporary buffer | Coordinate responses/streams | Duration and access paths |
| Access logs | Operations, investigations | Fields, storage region, read access, duration |
| WAF raw samples | Attack investigations | Sampling, content, vendor dependencies |
| Bot fingerprints | Abuse prevention | Stable IDs, purpose linkage, how long kept |
| Analytics metrics | Performance statistics | Can aggregates or buckets suffice? |
| Support tickets | Config/incident troubleshooting | Who views, screenshots/logs, deletion limit? |
| Backup/log archives | Recovery or retention duties | Restore procedures, isolation, and expiry |
| Edge function state | Personalization state at edge | Keys/TTL, regions, and deletion |
| Vendor subprocessor copies | Sub-services | Flow-down controls and verification |

### 26.1. One Retention Number Does Not Fit Every Layer

`30 days` may or may not fit **one log type for a specific purpose**. Do not apply it as a blanket rule across profile contents, bot telemetry, backups, and transfers. Examine **purpose, legal requirements, risk, and enforceability**.

### 26.2. Minimize Frequency Too

Logging every individual request is not always necessary to track error rates. For some metrics, **aggregate counters or well-designed sampling** can work, while still governing data during aggregation.

## 27. Data Subject Rights with CDNs and Intermediaries

When an individual exercises rights under applicable law—such as access, rectification, deletion, restriction, objection, or withdrawing consent within relevant scope—you must know which copies and entities their data traverses.

### 27.1. Multiple Rights Layers

- **Business data:** Profiles, scores, files at origin.
- **CDN cached objects:** Edge copies of responses/files.
- **Request metadata:** IP, request ID, URL, bot scores, logs.
- **Vendor data:** Support tickets, analytics, security telemetry.
- **Derived data:** Risk scores, classifications, AI inferences.
- **Subprocessors:** Copies or access at downstream parties.

### 27.2. Do Not Promise Absolute Unconditional Deletion

A valid deletion request must be evaluated against **specific conditions, exceptions, and retention duties**. Some processing may need restriction while retaining other records on valid bases. Log **received, scoped, cascaded, executed, verified**.

### 27.3. Origin Deletion Is Not the End

If origin deletes a sensitive document while CDN still serves the cached file via an old signed URL, rights/controls failed across the path. Require:
1. Block/revoke at origin and auth layer.
2. Purge caches across right keys/variants.
3. Check still-valid signed URLs.
4. Reconcile logs, vendors, and other copies per policy.
5. Record evidence and handle open failures.

### 27.4. Log Access Requests Must Avoid Disclosing Others

A log may contain shared network IPs or requests from multiple people. When fulfilling access rights, verify identity/scope and avoid disclosing others’ data or sensitive security details contrary to applicable duties.

## 28. CDN Vendor and Subprocessor Controls

### 28.1. A CDN Vendor May Perform Multiple Functions

The same provider may supply:
- CDN content caching.
- DNS.
- WAF/bot management.
- Edge compute.
- Analytics.
- Logging and SIEM integrations.
- Remote support and incident response.

**Roles, purposes, and recipients for each feature may differ**, not just one line “CDN processor” for everything.

### 28.2. Required Inventory Items

| Item | Sample Fields |
| --- | --- |
| Legal entity | Vendor legal entity, product/service |
| Activity | CDN static serving, WAF screening, log ingestion |
| Data | IP, URL, cookies, request body, content |
| Role | Controller/processor/recipient assessment per activity |
| Onward recipients | Subprocessors, regions, access |
| Contract | DPA/instructions, version |
| Transfer conditions | Legal assessment, mechanism where applicable |
| Access permissions | Admin, support, API tokens, JIT/PAM |
| Retention | Caches, logs, support, backups |
| Rights | DSAR channel, purge/delete APIs, and verification |
| Change control | SDK/CDN features, regions, subprocessors, terms |
| Exit | Stop traffic, revoke secrets, purge, export, and delete |

### 28.3. Read “Global Service” Terms Carefully

A global service may use multiple processing and support regions. If the enterprise has specific legal/customer constraints, **verify whether the product/tier supports suitable restrictions**, which scopes remain excluded, and failover behavior.

### 28.4. A DPA Does Not Replace a Transfer Assessment

A DPA governs controller–processor relationships, but **does not automatically satisfy all cross-border transfer conditions** or permit new marketing/training uses. Separate role assessment, transfer assessment, and data use restrictions.

## 29. Framing “Transfer Conditions” as Verifiable Questions

A flow-level assessment table should state:

1. **Applicable laws and jurisdictions** for which activity?
2. What is **personal data** under that law? Any children’s/sensitive data?
3. Who specifically are the **exporter** and **importer/recipient**?
4. In which **legal entities/regions** are they located; do they differ?
5. Is there **disclosure/making available** to another party?
6. Is data **merely routed, read in plaintext, logged, cached, edge-processed, or remotely accessed**?
7. Does this scenario **meet the legal regime’s transfer definition**?
8. If yes, what **mechanism and required conditions** apply?
9. Do destination laws, access powers, and **supplementary measures** need assessment?
10. Do **subprocessors, failover, support, or telemetry** create separate flows?
11. What **transparency/notices or individual choices** are required?
12. Are **configuration evidence, tests, and authorized approvals** in place?

### 29.1. An Answer Cannot Just Be “The CDN Has Servers in the US”

A single POP location is insufficient. Organizations must know **data items, recipients, activities, processing locations, legal regimes, and conditions**. Similarly, “CDN in Vietnam” does not resolve logs sent abroad.

### 29.2. Distinguish “User Abroad” from “Vendor Importer”

When an individual directly accesses a service while abroad, it creates international traffic, yet **does not automatically match a controller/processor sending data to an importer** across all legal frameworks. Assess the real relationship rather than inferring from IP coordinates.

## 30. Service Continuity and Failover Should Not Undermine Control

A CDN may automatically reroute or switch origins when the active point fails.

### 30.1. Two Common Designs

- **Fail-open (regarding region constraints):** Route requests to any available region.
- **Fail-closed for constrained flows:** Do not process through unapproved/unassessed regions; return an error or an approved alternative path.

Practical choices must weigh **legal duties, service criticality, user impact, and lawful exceptions**. One option cannot fit every service.

### 30.2. Design Fallbacks by Data Category

| Resource | Fallback to Consider |
| --- | --- |
| Public assets | Broader CDN if metadata is assessed suitable |
| Non-identifying public pages | Conditional alternative edge regions |
| Account APIs | Assessed regions or temporary pause of sensitive features |
| Personal files/scores | Do not automatically route through unqualified regions |
| Critical emergency systems | Pre-assess continuity plans and exception conditions before incidents |
| Security logs | Restrict content/regions or minimal event-logging modes |

### 30.3. DR Drills Must Test Data, Not Just Uptime

A recovery drill should check:
- Actual new edge/origin regions used.
- Where logs/WAF/analytics continue processing.
- Whether restriction permissions, choices, and retention hold.
- No resurrection of purged caches/objects.
- How admin permissions/service tokens/backups change.
- Whether notices/evidence/transfer mechanisms remain valid.

## 31. Controlling Staff Access at CDNs and Intermediaries

### 31.1. Operators Can Reach Data via Multiple Paths

- CDN/cache configuration dashboards.
- WAF event viewers.
- Log analytics/search.
- Support consoles and incident systems.
- Object stores holding logs or cache artifacts.
- Cloud IAM and backup read permissions.
- Edge function deployments/secret stores.
- Tokens that alter origin routing.

### 31.2. Admin Rights Do Not Equal Content Read Rights

An engineer tuning TTL/cache rules may only need **configuration rights**, not learner profile read access. Separate **control plane** and **data plane**, enforcing least privilege, separation of duties, and JIT/PAM where appropriate.

### 31.3. Support from Other Countries

For remote access permissions:
- Identify access locations and actors.
- Separate metadata access from raw bodies/logs.
- Bind to tickets/cases and time limits.
- Verify transfer/processing conditions if law applies.
- Audit the real actor.
- Revoke afterward and check permissions on logs/backups.
- Do not assume “remote access is just viewing on screen so no processing occurs.”

### 31.4. Internal Processing Within the Same Legal Entity Requires Separate Assessment

You cannot assume all foreign employee access automatically qualifies as a “transfer” under the exact criteria for two distinct legal entities, yet **access, security, accountability, and other laws may still apply**. Examine the applicable legal regime and actual entity structure.

## 32. Monitoring, Incident Investigation, and Privacy Evidence

### 32.1. Incidents Potentially Involving CDNs

- Edge serving the wrong user’s personalized response.
- Tokens leaking into logs/WAF samples.
- Private files cached or exposed via origin ACLs.
- CDN rules routing APIs to out-of-design regions.
- Vendor staff viewing logs outside tickets.
- Session replay or analytics auto-sending data.
- Bot management creating unassessed identity linkages.
- New subprocessors receiving data bypassing change control.
- Signed URLs leaked, unauthorized downloads.
- Restores resurrecting revoked files or rules.

### 32.2. Information to Collect

- Request/route, timestamps, and edge/origin configuration versions.
- Which data/subject groups were affected.
- Were there cache hits and cross-user responses?
- Which log paths, vendors, and subprocessors received data?
- Were there further accesses, exports, retries, or copies?
- Which rights, processing conditions, or contract scopes apply?
- Were containment, rule fixes, purges, and secret rotations completed?
- Is incident notification assessment required under applicable law?
- Verified non-recurrence across edges/regions?
- Evidence and owner tracking residual risks?

### 32.3. Do Not Take “Cache Purged” as Proof All Consequences Ended

A cache leak that served A’s data to B can create impacts outside the CDN. Purging stops continuation, but you must assess **who received it, files downloaded, and notification/remediation duties**.

### 32.4. Preserve Evidence Without Creating Endless Sensitive Copies

Collect only information needed for investigation; restrict viewers, storage location, retention, and integrity controls. If retaining incident-related copies is required, enforce clear purpose/authority and procedures.

## 33. Connecting CDNs with Other Processors and Providers

An app may use:
- CDN A.
- WAF B.
- Logging C.
- Analytics SDK D.
- Cloud origin E.
- AI provider F.
- DR vendor G.

These parties may act as **different recipients/processors or roles**. One contract with CDN A **does not automatically govern** all data flowing through B–G.

### 33.1. Processing Chain Diagram

```mermaid
flowchart TD
    U["Web/mobile"] --> CDN["CDN A"]
    CDN --> WAF["WAF B"]
    WAF --> CLOUD["Cloud origin E"]
    CDN --> LOG["Log provider C"]
    WAF --> LOG
    U --> SDK["Analytics SDK D"]
    CLOUD --> AI["AI provider F"]
    CLOUD --> DR["DR / backup G"]
    P["Roles, purposes, regions, permissions, retention"] -.-> CDN
    P -.-> WAF
    P -.-> LOG
    P -.-> SDK
    P -.-> CLOUD
    P -.-> AI
    P -.-> DR
```

### 33.2. Each Recipient Needs Specific Identification

The catalog should record:
- Legal entity and product/service tier.
- Activity and purpose.
- Actual role per flow.
- Data sent to it.
- Processing paths and subprocessors.
- Regions and remote access.
- Statutory transfer conditions.
- Contracts and owner.
- Retention/deletion/rights.
- Change mechanisms and evidence.

### 33.3. When Recipients Are Unclear, Do Not Send Real Data to “Try It Out”

Use synthetic data and evaluation environments, or keep features disabled, rather than testing with real learner records before confirming scope.

## 34. Connecting to Transparency and Individual Choices

### 34.1. Users Need to Understand Processing Per Disclosure Duties

A privacy notice under applicable law may need to describe:
- Data types received during access.
- Purposes such as content delivery, security protection, analytics.
- Recipients/categories of recipients and processing activities.
- International processing/transfer details where applicable.
- Retention or corresponding criteria.
- Individual rights and contact points.
- Choice/consent mechanisms where required.

### 34.2. Do Not Bundle Security Logs with Marketing Tracking

The same CDN provider may offer both WAF and marketing analytics. These two purposes are not identical:
- Security events have distinct necessity criteria and risks.
- Ancillary analytics have separate fields, IDs, durations, and conditions.
- Security data must not automatically be used for ad profiling.
- Do not use one `allow_all` checkbox as a universal legal basis for all processing.

### 34.3. Purpose-Based Consent Where Applicable

If an activity genuinely relies on consent under law, verify **conditions and purpose were met prior to collection/sharing**, alongside withdrawal state and vendor impact. Accepting general terms or browser cookie permissions does not carry identical legal weight in all cases.

### 34.4. Does Changing a CDN Require Updating the Notice?

Cannot be answered solely by “switching providers.” Examine data, purpose, recipients, processing regions, impacts, and transparency obligations. For material changes, updates/choices may be needed under specific requirements; **do not edit notices to retroactively legitimize past non-compliant activities**.

## 35. Children’s Data, Vulnerable Groups, and Sensitive Data

### 35.1. Unexpected Data Paths

- URLs to psychological support programs.
- Private lesson pages about health.
- Submission files containing personal info.
- Parent support chats.
- “Dropout risk” events from edge analytics.
- IP addresses of learners accessing from specific areas.
- Captcha/bot signals mislabeling user groups.

### 35.2. Practical Risk Reduction

1. Keep sensitive content out of URLs.
2. Avoid public caching of private responses.
3. Keep raw bodies/files out of WAF logging when unnecessary.
4. Separate domains/routes for sensitive data APIs where helpful.
5. Audit vendor support/admin permissions, especially across multiple regions.
6. Do not emit detailed tracking events for other purposes without assessment.
7. Reduce retention and subprocessor access.
8. Assess impacts on children/vulnerable groups under applicable law.
9. Verify notices and legal guardian rights where relevant.
10. Test with **synthetic data**, avoiding sending real medical records/documents into test tools.

### 35.3. Do Not Conclude “Anonymous” from Removing Names

IPs, device IDs, URLs, and interaction sequences can link back to individuals. **Pseudonymization does not automatically equal anonymity** and does not erase obligations.

## 36. PIA/DPIA Screening for CDNs and Intermediaries

Certain changes should trigger an impact assessment or review of **PIA/DPIA/transfer assessment** duties:
- Sensitive/children’s data passing through foreign edges.
- Caching personalized content across multiple regions.
- Edge AI analyzing learner data.
- WAF performing large-scale fingerprinting/behavioral profiling.
- Combining CDN logs and analytics to build user profiles.
- Multiple subprocessors and cross-region transfer chains.
- Inability to verify deletion/retention at edges/logs.
- Broad support permissions or sensitive remote access.
- Failover capable of shifting data to unassessed regions.
- Data used to make high-impact decisions.

### 36.1. Questions That Must Be in the Assessment

1. Purpose and **necessity** of each CDN/WAF feature.
2. Relevant data and subjects.
3. Options **not to collect / to reduce data**.
4. Recipients, roles, and processing paths.
5. Territories and applicable laws, transfer conditions.
6. TLS termination, logs, caching, and edge compute.
7. Support staff/subprocessors and permissions.
8. Retention, purge, deletion, backups.
9. Individual rights and choices.
10. Consequences of cross-user leaks, profiling, and sensitive info exposure.
11. Safeguards, testing, and residual risks.
12. Decision maker, evidence, and re-assessment triggers.

### 36.2. PIA/DPIA Is Not a Checkbox Form for Points

An assessment full of checkmarks without knowing **where edges sit, who receives logs, and which routes cache** fails to address actual risks. Architectural and runtime evidence are needed.

### 36.3. Lesson from Features Framed as “Just Speeding Things Up”

Enabling “cache all” or “enable edge AI” can transform a request flow once confined to a regional origin into **multi-region edge processing of personal data**. That is a major privacy shift even if Product calls it “performance optimization.”

## 37. Testing CDN Flows with Synthetic Data

### 37.1. Environment Preparation

- Two synthetic accounts in two tenants/classes.
- Synthetic public and private resources.
- Synthetic short-lived signed URLs.
- Synthetic sensitive-data API routes.
- Simulated purpose-based choice/consent modes.
- Test support account with restricted permissions.
- Permitted regions/edges and simulated failover where supported.
- Request and log observation tools in the test environment.

### 37.2. General Test Matrix

| Case | Test | Expected Outcome |
| --- | --- | --- |
| Public assets | Load static images repeatedly | Cached per policy; carries no excess cookies if designed so |
| Private API | Two accounts call the same URL | No cross-user/cross-tenant cache leak |
| Cache override | Enable rule overriding origin headers in test | Detects configuration potentially violating no-store |
| Expired signed URL | Re-call old link | No access past expiry/policy |
| Shared link | Use URL from another client | Scope policy enforced per design |
| WAF debug | Send synthetic payload containing token | Token does not appear in logs/vendors |
| IP/header spoof | Send fake X-Forwarded-For | Origin rejects headers from untrusted sources |
| Query PII | Send synthetic fields in URL | Absent from logs/analytics per test criteria |
| Edge function | Call unauthorized route | No personal data returned |
| Analytics pre-condition | Open page before conditions met | Does not invoke gated tools |
| Choice change | Withdraw choice then retry | Does not send activities lacking valid conditions |
| Purge | Delete synthetic file, check multiple edges | Stale copies no longer served post-execution |
| DR failover | Switch to backup origin/edge | Uses only assessed/permitted regions |
| CDN support | Read logs outside ticket | Denied, appropriate audit logged |
| New subprocessor | Change synthetic log destination | Change detected, blocked if conditions unmet |
| CDN disable | Remove route/disable feature | Data no longer sent via old endpoint |
| Restore | Restore old config | Does not resurrect wrong rules or revoked rights |
| Tracing | Trigger app error with synthetic data | Does not export raw sensitive bodies |

### 37.3. Test Both Cache Hit and Cache Miss

A route may behave properly when hitting origin (cache miss), yet fail when served from edge (cache hit). Test:
- First request.
- Repeat request.
- Different user/tenant.
- Changed headers/cookies.
- Logout and expired session.
- Post-purge or rule update.
- Multiple regions/POPs where possible.
- When origin returns errors/redirects.

### 37.4. Do Not Send Real Data to Unapproved Regions to Test

Measure with **synthetic profiles and authorized environments**. To verify transfer mechanisms, use data-minimized configs/logs/traces, vendor documentation, and authorized safe tests.

## 38. Observing Effectiveness of CDN Controls

### 38.1. Suggested KPIs

| KPI | Meaning | Note |
| --- | --- | --- |
| % of data routes with owner and purpose | Inventory coverage | Unmapped routes must not be assumed “no data” |
| % of personal routes with verified cache policy | Cross-leak risk reduction | Headers alone are insufficient |
| Number of cache leak/cross-tenant test failures | Isolation effectiveness | Do not use “0 incidents” in place of testing |
| % of log fields following allowlists | Telemetry data reduction | Do not put excess PII into checks |
| Number of unassessed endpoints/vendors | Shadow processing | Inspect client-side too |
| % of regional constraints verified | Location accountability | Runtime regions may drift over time |
| % of downstream purges/DSARs verified | Rights effectiveness | ACK is not done |
| Number of raw request samples outside rules | WAF exposure risk | May hold secrets/PII |
| % of JIT vendor support expiring within scope | Access control | Check actual tokens/caches |
| Number of failovers exceeding assessed regions | Critical drift | Needs alerts/permission limits |
| % of CDN changes with privacy review | Change governance | Reviews must have real substance |
| Number of overdue critical findings | Unresolved risks | Do not close as “noted” |

### 38.2. “100% TLS” KPI Does Not Equal Good Privacy

TLS is foundational transport security, yet does not prove:
- Caches do not leak data.
- Vendors do not keep excess logs.
- No unassessed subprocessors exist.
- Data does not go to wrong regions.
- Processing purposes and rights are right.
- Support staff lack improper access.

### 38.3. Monitoring Must Also Respect Privacy

Do not build a per-user fingerprint/geo-history database **just to audit the CDN** if aggregate stats and audit metadata suffice. Privacy verification itself requires data minimization.

## 39. Change Management for CDN, WAF, and Proxies

### 39.1. Changes That Should Trigger Reviews

- Adding domains/routes through the CDN.
- Changing TLS termination/origin TLS modes.
- Enabling `cache everything`, raising TTLs, tiered caching.
- Adding WAF rules with request-body capture.
- Enabling bot fingerprinting or new challenge vendors.
- Adding edge functions/AI/inference.
- Enabling new logging/tracing/analytics.
- Changing log storage regions or subprocessors.
- Enabling geo-routing or failover.
- Changing caching of personal APIs/HTML.
- Updating SDKs, JS tags, or API gateways.
- Changing support/admin IAM or incident exports.
- Moving origins/databases or adding replicas.
- Editing notices, purposes, or processing conditions with technical impact.

### 39.2. Change Workflow

```mermaid
flowchart TD
    A["Propose CDN/proxy/edge change"] --> B["Identify data categories and purpose"]
    B --> C["Assess regions, vendors, transfers, subprocessors"]
    C --> D["Check cache/TLS/logs/rights/retention"]
    D --> E["Legal/privacy/security review by risk"]
    E --> F{"Deployment conditions met?"}
    F -- "No" --> G["Keep affected flow in safe state"]
    F -- "Yes" --> H["Deploy with synthetic data tests"]
    H --> I["Verify edge/origin/telemetry paths"]
    I --> J{"Matches scope and policy?"}
    J -- "No" --> K["Rollback/disable and investigate"]
    K --> C
    J -- "Yes" --> L["Record evidence, monitor, and set re-review"]
    G --> C
```

### 39.3. Do Not Classify by “Minor Infra Change” Label

A couple of config lines can turn private responses into public caches or shift the entire international processing path. Change control should classify by **data impact**, not line count.

### 39.4. Rollback Can Restore Old Bugs

If rolling back restores a policy that once mis-cached or processed in an invalid region, rollback **is not a safe option**. Maintain verified baselines and re-test permissions/retention after rollbacks.

## 40. Responsibility Assignment and RACI

A CDN can be configured in minutes yet impacts **product, data, security, privacy, legal, procurement, and vendor management**. Avoid situations where engineers assume contracts were reviewed while legal assumes processing regions were technically verified.

**RACI**: **R** is Responsible (executes), **A** is Accountable within internal workflows, **C** is Consulted, **I** is Informed. RACI does not transfer or erase statutory obligations of legal entities under applicable law.

| Activity | Product/Data owner | Platform/SRE | Security | Privacy/Legal | Vendor owner |
| --- | --- | --- | --- | --- | --- |
| Define purpose and necessity | A/R | C | C | C | I |
| Build data map from client to edge, logs, and origin | C | A/R | R | C | C |
| Classify roles, transfers, and relevant laws | C | C | C | A/R | C |
| Contracts/CDN processors and subprocessors | C | C | C | R | A/R |
| Design TLS/cache/routing | C | A/R | R/C | C | I |
| Minimize logs, IPs, headers, and WAF telemetry | R/C | R | A/R | C | C |
| Multi-user/tenant and multi-edge testing | R | A/R | R | C | C |
| Approve putting real data into flow | A per authority | R/C | C | C | C |
| Audit support permissions and edge secrets | C | R | A/R | C | R/C |
| Coordinate purges, rights, and deletion | A/R | R | C | C | R |
| Respond to data leaks/wrong-region routing | C | R | R | R | C |
| Assess changes and CDN termination | A/R | R | R | C | R |

### 40.1. More Than One Person “Owns the CDN”

Product/data owners explain **data and purpose**; platform defines **routes, caching, termination, regions**; security defines **threats and controls**; privacy/legal defines **conditions and liabilities**; vendor owners verify **contracts, subprocessors, and exits**.

### 40.2. Role of DPO Where Applicable

A DPO can advise and monitor per function/applicable law, yet **does not replace the party deciding purposes or the controller’s obligations**. Specific assignments must preserve appropriate independence.

## 41. Scenario 1: CDN Serving Only Public Images and CSS

### 41.1. Context

A learning website places logos, CSS, JavaScript, and landing-page images on a global CDN. Account APIs continue running at the chosen origin. The project team concludes: “Serving only public files means zero personal data.”

### 41.2. Nuances to Distinguish

Files **may be public**, yet requests downloading them can carry IPs, timestamps, paths, user agents, cookies, or referrers depending on config. The CDN may also generate access logs, bot scores, and security telemetry.

### 41.3. Better Design

1. Keep public assets separate from profile APIs.
2. Avoid putting learner emails/IDs in asset paths.
3. Do not send session cookies with static requests where architecture allows.
4. Cache only files confirmed public.
5. Check whether CDN logs and WAF/challenges introduce new recipients.
6. Identify metadata processing regions, retention, vendors, and subprocessors.
7. Assess processing and transfer conditions under applicable law.
8. Test requests with synthetic data when enabling new features.

**Lesson:** Public content does not turn **request metadata** into anonymous data; nor does a public file on a global CDN equate to transferring full learner profiles abroad.

## 42. Scenario 2: Learning Progress Exposed Due to Wrong Cache Key

### 42.1. Context

A CDN has a rule `cache all GET responses`. `GET /api/progress` returns JSON keyed by session cookie. Learner A sends a request first; learner B calls the exact URL and receives A’s data from edge cache.

### 42.2. Root Cause Analysis

- Cache key depended solely on URL.
- Personalized responses were not bypassed.
- CDN overrode `no-store` policies.
- Testing checked only cache miss paths.
- Origin authorization **never ran** when edge returned the cached object.

### 42.3. Remediation and Prevention

1. Stop shared caching on private routes.
2. Purge affected objects and variants.
3. Scope timeframe, edges, and wrong recipients using appropriate evidence.
4. Assess impact and incident obligations, not just fixing performance.
5. Fix policies: private responses never public-cached, or use proven scoped architecture.
6. Test synthetic accounts A/B across two tenants, hit/miss, different cookies, signed URLs, and redirects.
7. Reconcile logs, processing regions, vendors/subprocessors, and generated copies.
8. Verify permissions after release/rollback.

**Lesson:** Caching is part of **authorization and privacy protection**, not merely an acceleration tool.

## 43. Scenario 3: WAF Logging Full Sensitive Counseling Forms

### 43.1. Context

A learner support form accepts notes on personal circumstances, health, or family. To investigate bots, the WAF enables request-body logging and forwards logs to a monitoring tool outside the origin region.

### 43.2. Mandatory Questions

- Is logging the raw body needed, or just route, rule match, timestamp, size, and outcome?
- Does the data involve children or third parties?
- Which logging vendors and subprocessors receive copies?
- Do remote support staff have view permissions?
- What are retention and handling of out-of-scope received data?
- Are there legal conditions for processing/transferring data for this activity?
- Are less intrusive security controls available?

### 43.3. Remediation

Reduce or disable unnecessary body logging; use source allowlists and redaction; inspect WAF samples, queues, log vendors, and support permissions; test only with synthetic data; handle generated copies per expert assessment, recording findings and evidence.

**Lesson:** Security purposes may be legitimate, yet **do not automatically require copying entire sensitive form contents**.

## 44. Scenario 4: Domestic Origin, International Failover

### 44.1. Context

A learning system stores records at an origin in the chosen region. The CDN has failover to an origin in another country to preserve uptime. Only during a drill does operations discover learner APIs fail over too.

### 44.2. Two Assessment Groups

**Technical:** Do requests send profile content? Are there out-of-region replicas/backups? Do WAF, logs, edge regions, support permissions, and secrets change? Does data persist after failback?

**Legal/privacy:** Are there different recipients, which activities meet transfer definitions, which conditions/mechanisms apply, are children/sensitive data involved, and what transparency and rights are impacted?

### 44.3. Control Direction

- Classify **public** and **private** routes before failover routing.
- Assess backup regions and recipients **before incidents occur**.
- For unqualified flows, use fail-closed or pre-reviewed alternatives.
- Test APIs, logs, WAF, queues, and backups with synthetic data.
- Verify sync of rights states, retention, and deleted data on restore.
- Log failover events and accountable persons.
- Re-assess when laws or services change.

**Lesson:** Disaster recovery is a **data lifecycle decision**, not just an SLA/uptime decision.

## 45. Scenario 5: Signed URLs for Private PDFs

### 45.1. Context

A platform generates signed links for parents to download academic transcripts. Links expire in 24 hours and pass through a CDN; the edge caches the PDF for 12 hours. A link gets forwarded to another person.

### 45.2. Risks

A signed URL can act as a **bearer capability**: anyone holding the valid URL can download within valid token scope. Expiry does not delete already-downloaded files; caches and logs also create copies.

### 45.3. Risk-Reducing Design

1. Check if links must bind to session/identity and profile scope.
2. Use short-lived tokens, clear scope, and revoke/one-time capability where suitable.
3. Avoid putting names, IDs, or sensitive notes in paths/queries.
4. Do not log full URLs containing signatures.
5. Consider blocking shared caching for personal PDFs.
6. Verify permissions and purge when user states change.
7. Test multiple users, expirations, cache hits/misses, and processing locations.
8. Assess consequences if downloaded files are shared.

**Lesson:** Signed URLs aid access control, yet **do not guarantee the final recipient is authorized or all copies vanish**.

## 46. Scenario 6: Mobile App, CDN, SDKs, and Offline Queue

### 46.1. Context

A language-learning app uses a CDN for images, a global API gateway for progress, crash reporting SDKs, WAF/challenges, and an offline queue syncing events. The product team inventoried only the origin database.

### 46.2. Diagram to Draw

```mermaid
flowchart TD
    M["Mobile app"] --> CDN["CDN assets"]
    M --> API["Global API edge / WAF"]
    M --> SDK["Crash reporting SDK"]
    M --> Q["On-device offline queue"]
    Q --> API
    CDN --> CLOG["CDN logs"]
    API --> ORIGIN["Origin / database"]
    API --> WLOG["WAF / API telemetry"]
    SDK --> SLOG["Vendor crash logs"]
    CLOG --> OBS["Observability subprocessor"]
    WLOG --> OBS
    P["Purpose + scope + approved regions"] -.-> CDN
    P -.-> API
    P -.-> SDK
    P -.-> OBS
```

### 46.3. Easily Missed Points

- Crash reports may contain tokens, URLs, or screen contents if misconfigured.
- SDKs send directly to vendors unseen by the origin.
- Offline events may transmit after choice states changed.
- Bot protection may generate IDs/fingerprints or call challenge providers.
- Logs and remote support occupy different regions than the origin.
- Video caches and course URLs can reveal sensitive topics.

### 46.4. Action Plan

Inspect network traffic at app launch, error/crash, offline→online transitions, and after choice withdrawal; disable unnecessary SDK events; minimize logs; split static/private; govern queues and retention; classify vendor roles per activity; assess processing regions; test every upgrade.

**Lesson:** A map showing only backend and database **does not accurately reflect international collection, sharing, or processing** of a mobile app.

## 47. Scenario 7: Edge Function Calling an AI Provider

### 47.1. Context

An edge function receives learner feedback, calls an AI API to summarize, and caches the result. It sends both `account_id` and free-form content to the provider.

### 47.2. Important Questions

- Is `account_id` genuinely needed by the model?
- Do prompts contain children’s data, health info, or third parties?
- In which region does the edge function run, and where does AI receive and store data?
- Does the provider perform logging, retention, training/model reuse, or use subprocessors?
- Do results create inferences/embeddings linked to a person?
- Are cached outputs scoped by tenant/user, or could they cross-serve?
- Can the edge token call other APIs or perform broad exports?
- Is there prompt injection risk in learner data?

### 47.3. Alternative Design

Minimize inputs and IDs; consider source-side/trusted-environment processing where feasible; separate inference evaluation from training; restrict edge egress and tokens; authorize at backend before prompt/retrieval; never shared-cache personal outputs; govern logs/embeddings/outputs; test injection with synthetic data; maintain a kill switch.

**Lesson:** Reducing latency with edge AI **can add recipients, processing regions, and derived data**, not just move code execution.

## 48. Scenario 8: CDN Support Accessing Logs from Another Region

### 48.1. Context

A CDN vendor advertises data storage in the designated region. Yet support staff in another region have access to view raw access logs for network-error tickets.

### 48.2. Items to Verify

| Question | Usable Evidence |
| --- | --- |
| Who accesses from where? | Legal entities, IAM, support locations, and audits |
| What do logs contain? | Schemas, synthetic samples, redaction policies |
| Are raw logs genuinely needed? | Tickets, rationale, minimal data level |
| Roles and activities? | Feature-based role assessment |
| Is there a legal transfer under applicable law? | Assessment of recipients, conditions, and territories |
| Are there subprocessors/backups? | Data flows and vendor disclosures |
| When does access expire? | JIT/TTL, actor, verification |
| How long are logs retained? | Retention and deletion evidence |

### 48.3. Options

Prefer data-minimized summaries; if raw data is needed, narrow by case and timeframe, with conditions, authority, and audits; scrub tokens/bodies before export; reconcile copies and vendor subprocessors; address legal transfers under the respective regime.

**Lesson:** “Stored in region A” does not automatically mean **inaccessible or unprocessed from region B**, yet avoid forcing legal conclusions before identifying activities and relationships.

## 49. Process from CDN Concept to Evidenced Operations

A **10-step** process:

1. **Purpose:** Define concrete benefits—accelerating public assets, protecting login, reducing API latency—instead of “turn CDN on for everything.”
2. **Classify:** Public/static, private accounts, sensitive records, logs, security, AI, and derived data.
3. **Data map:** Client → DNS/CDN/WAF/edge → origin → logs/queues/vendors → backups/DR; cover both requests and responses.
4. **Roles & laws:** Identify entities, purposes, regions, legal transfers, obligations, and mechanisms where applicable.
5. **Minimize data:** Minimize cookies, URLs, bodies, caches, logs, tracking, fingerprints, edge outputs.
6. **Controls:** TLS termination, origin TLS, cache keys, no-store, IAM, egress, regions, retention, vendors/subprocessors.
7. **Testing:** Synthetic A/B tenants, cache hit/miss, WAF, signed URLs, log samples, failover, purge, SDK updates.
8. **Approval:** Put real data into the flow only after mandatory conditions are identified/met; resolve findings.
9. **Operations:** Audits, monitoring, incident response, DSAR/deletion, change control, and clear owners.
10. **Review/exit:** When changing regions, features, subprocessors, or leaving a CDN, revoke keys, halt traffic, purge, and reconcile copies.

### 49.1. Sample Approval Record for Discussion

```json
{
  "change_ref": "CDN-CHANGE-EXAMPLE-042",
  "purpose_ref": "PUBLIC_STATIC_CONTENT_DELIVERY",
  "data_categories": [
    "public_assets",
    "connection_metadata"
  ],
  "data_flow_ref": "FLOW-PUBLIC-ASSET-v3",
  "processor_assessment_ref": "VENDOR-CDN-ASSESSMENT-v3",
  "transfer_assessment_ref": "REGION-REVIEW-v3",
  "cache_policy_ref": "CACHE-PUBLIC-v3",
  "log_policy_ref": "MINIMAL-EDGE-LOG-v3",
  "subprocessor_review_ref": "SUBPROCESSOR-REVIEW-v3",
  "synthetic_test_refs": [
    "NETWORK-TEST-042",
    "EDGE-LOG-TEST-042",
    "CACHE-TEST-042"
  ],
  "open_findings": ["VERIFY-FAILOVER-REGION"],
  "approved_for_live_data": false
}
```

This is synthetic data. `approved_for_live_data: false` means **do not enable real data flows** simply because a record exists; resolve missing conditions and obtain proper authorization.

### 49.2. Distinguish Review, Approve, Deploy, and Verify

- **Reviewed:** Someone analyzed the data/conditions.
- **Approved:** An authorized decision was issued.
- **Deployed:** Configuration exists in the environment.
- **Verified:** Requests/responses, regions/logs/caches, and rights operate within approved scope.

One status does not prove the others.

## 50. CDN and Intermediary Services Deployment Checklist

- [ ] Specific purposes exist for CDN, WAF, bot, logging, and edge functions.
- [ ] Public, private, sensitive, children’s, and derived data classified.
- [ ] Do not assume all packets crossing international routers are legal transfers under all laws.
- [ ] Do not label CDN TLS termination/cache/logging “mere transit” to ignore actual processing.
- [ ] Data map includes DNS, CDN, proxies, WAF, edge, gateways, origins, logging, queues, DR.
- [ ] Recipients, roles, processing regions, and subprocessors identified by activity.
- [ ] Current regulations and transfer conditions/mechanisms verified where applicable.
- [ ] Do not treat SCCs/DPAs as sufficient solutions for all flows/regions/purposes.
- [ ] Documented instructions and vendor/role assessments in place.
- [ ] Checked how origin region differs from edge/log/support/backup regions.
- [ ] Failover to unassessed regions does not auto-enable for sensitive data.
- [ ] TLS protected both client→edge and edge→origin.
- [ ] TLS termination point and edge data readability known.
- [ ] Do not treat E2EE as erasing all metadata obligations.
- [ ] Static assets separated from private APIs where reducing risk.
- [ ] Unnecessary cookies/identifiers avoided with static assets where avoidable.
- [ ] Routes with personal data have cache policies and hit/miss tests.
- [ ] Private pages/APIs not shared-cached by blanket rules.
- [ ] Cache keys include user/tenant scope and do not expose secrets.
- [ ] Checked `Cache-Control` rule overrides, tiered/stale caching.
- [ ] Signed URLs have appropriate scope, expiry, revocation; full signatures not logged.
- [ ] URLs/queries free of emails, tokens, health data, or excess IDs.
- [ ] `Authorization` headers, cookies, and request bodies not logged beyond purpose.
- [ ] Proxy chains and client identity headers authenticated from proper sources.
- [ ] WAF raw samples, fingerprints, and bot telemetry limited in collection/retention.
- [ ] CAPTCHA/challenges and external scripts inventoried.
- [ ] Edge functions have code review, minimal tokens, egress allowlists, and owners.
- [ ] Edge AI/analytics have separate purpose, vendor, inference/training reviews.
- [ ] Field allowlists exist for request/response logs/telemetry.
- [ ] Logs and monitoring vendors have access restrictions and separate retention.
- [ ] Browser/operator dashboards not used as sole proof of data location.
- [ ] Data lineage covers caches, logs, queues, backups, downloads, and subprocessors.
- [ ] Deletion/restriction rights linked to purges, origins, vendors, and related copies.
- [ ] Purge ACK distinguished from execution and verification.
- [ ] Consent-based activities align with purpose/state where applicable.
- [ ] Transparency/notices and subject rights meet respective legal requirements.
- [ ] PIA/DPIA/transfer assessments screened where required.
- [ ] A/B and cross-tenant tests run with synthetic data on edge cache hit/miss.
- [ ] Failover, signed URLs, WAF logs, SDKs, and restores tested.
- [ ] Vendor support access bound to ticket/scope/TTL, actor audited.
- [ ] Runbooks exist for cache leaks, log leaks, wrong-region processing.
- [ ] Change control covers caching, TLS, WAF, analytics, edge AI, regions, subprocessors.
- [ ] Rollback does not restore flawed old policies or revoked permissions.
- [ ] Accountable persons, remediation, and deadlines assigned by risk.
- [ ] Exit plan exists: stop traffic, revoke secrets, purge, vendor retention/deletion.
- [ ] Open findings reported honestly, never falsely marked complete.
- [ ] Scope safety/compliance claimed only with live runtime evidence.

## 51. Common Misconceptions

**“Origin is domestic so there are no international data flows.”** Not necessarily. Edge, WAF logs, support, subprocessors, and DR may create other flows.

**“Packets traversing a foreign router are a legal transfer under every law.”** Incorrect. Legal criteria and actual activities must be analyzed.

**“CDN only serves images so it processes no personal data.”** CDNs may receive IPs, URLs, cookies, logs, or security signals.

**“HTTPS means only origin can read requests.”** Not always true when a CDN terminates TLS.

**“E2EE means no personal metadata remains.”** Incorrect; addresses, timestamps, lengths, and other signals remain linkable.

**“CDN region in dashboard guarantees logs/support stay there.”** Must verify feature scope, subprocessors, and access rights.

**“Not storing content at edge means no processing.”** Receiving, reading, analyzing, or writing telemetry are also activities to consider.

**“A `no-store` header always beats every cache rule.”** Not guaranteed; must be tested.

**“`Vary: Cookie` always prevents cross-user leaks.”** Not certain; cache keys and auth must be verified.

**“Origin authorization suffices even on edge cache hit.”** Incorrect if edge serves responses before origin checks run.

**“CDN purge deletes all data.”** No; logs, backups, browser caches, exports, or other vendors may retain copies.

**“Signed URLs cannot be misused before expiry.”** Links can be forwarded to others.

**“HTTPS URLs cannot enter logs.”** Endpoints/CDNs/gateways can log paths and queries.

**“`X-Forwarded-For` is always the real IP.”** Not if headers are spoofed and proxy chains are not properly trusted.

**“WAF is for security so all fingerprinting is permitted.”** Must examine necessity, purpose, retention, and processing conditions.

**“Signing a DPA makes global processing automatically compliant.”** No; transfers, regions, and subprocessors carry separate conditions.

**“SCCs resolve every data transfer law.”** No; they are an instrument within specific regimes with conditions.

**“A CDN IP address maps to one fixed POP.”** Anycast and routing can shift processing points.

**“Traceroute fully reveals everywhere data is stored/viewed.”** It omits logs, backups, support, and much app processing.

**“Failover is not a privacy issue.”** It can change recipients, regions, and copies.

**“Support abroad only views on screen so needs no assessment.”** Remote access can engage processing/rules requiring review.

**“Stopping CDN use automatically deletes copies.”** Must manage exit, logs, retention, purges, and subprocessors.

**“Edge AI does not transfer data because code runs at the edge.”** Edge code may send prompts/outputs to another provider.

**“All CDNs require the exact same consent checkbox.”** No universal rule; laws and purposes vary.

**“General marketing consent validates WAF/bot/analytics.”** No; separate purposes and conditions.

**“Deleting at origin completes erasure rights in all scenarios.”** Must check caches, links, logs, vendors, and specific duties.

**“A security-certified WAF already has compliant retention and purpose.”** Certifications do not replace reviewing data and contracts.

**“Stripping names from CDN logs makes them anonymous.”** IPs, request IDs, behavior, and combined data can identify.

**“Having a past PIA means no re-review when enabling edge AI.”** Changing purposes/flows can mandate reassessment.

## 52. Self-Check Questions

1. How does a CDN differ from an origin?
2. Name six intermediary services that can sit along a request path.
3. Distinguish data plane, cache, and telemetry.
4. Why can IPs and URLs relate to individuals?
5. Are network transit, processing, and legal transfer the same?
6. Why must every foreign router not be treated as a legal transfer under the same law?
7. What can a TLS-terminating CDN read?
8. Does E2EE render all metadata anonymous?
9. Where can query strings expose data?
10. What does it mean that a signed URL is a bearer capability?
11. What risk arises when a cache key lacks tenant/user scope?
12. Why is `Cache-Control: no-store` insufficient without testing?
13. Why test both cache hits and misses?
14. How does cache TTL differ from access log retention?
15. Does a successful purge mean all copies disappeared?
16. What derived data can a WAF create?
17. Why must bot fingerprints be assessed for purpose and retention?
18. How can edge functions introduce additional recipients?
19. Distinguish origin, edge, and processing footprint.
20. Why does an anycast IP not pin down one processing country?
21. What data might DNS resolvers and authoritative DNS not see identically?
22. List five data paths that can sit outside the origin region.
23. When using GDPR guidance, which exporter/importer relationships must be examined?
24. Do SCCs automatically make all transfers compliant?
25. Why should SCCs not be applied as a universal tool for every law?
26. For Vietnam, what must be checked before drawing conclusions on an international CDN?
27. Beyond caching, which paths must a CDN data map include?
28. What risk does separating static/public assets from private APIs reduce?
29. Should raw Authorization headers, cookies, and signed URLs be logged?
30. Why establish a trusted proxy chain?
31. Can a CDN/WAF vendor have multiple roles per activity?
32. Why does a DPA not replace a transfer assessment?
33. When failing over to an unassessed region, how can you design safely?
34. How can a WAF challenge introduce a new recipient?
35. How do you test cross-user cache leaks without real records?
36. When deleting a personal file, which layers must be checked?
37. Which dimensions must foreign remote support examine?
38. List triggers requiring reassessment of CDN configuration.
39. After a cache leak, what must be handled beyond purging?
40. Does a “100% HTTPS” KPI prove data is not misused?
41. What personal derived data can edge AI produce?
42. Does RACI replace statutory obligations of controllers/processors?
43. Why can raw WAF body logging impact children?
44. Does signed URL expiry delete PDFs someone already downloaded?
45. When leaving a CDN provider, what must happen to secrets, logs, and caches?
46. Give three reasons `region=VN` does not prove all data remains domestic.
47. Distinguish reviewed, approved, deployed, and verified.
48. What conditions must be verified before sending real data to a new region?
49. Why can nameless logs still be personal data?
50. Name five evidence types to answer where data travels through a CDN.

**Answer Hints:**

1. CDN is the edge distribution/processing layer; origin is the source system.
2. DNS, CDN, WAF, reverse proxy, API gateway, load balancer; also service mesh/observability.
3. Data plane receives/forwards requests; cache holds copies; telemetry generates logs/metrics.
4. They can link to accounts, devices, locations, or behavioral sequences.
5. No; network path, processing activity, and legal concepts differ.
6. Must assess recipients, disclosures, countries, laws, and actual activities.
7. Headers, URLs, cookies, bodies, responses depending on TLS config/leg.
8. No; metadata and linkability remain.
9. Browser history, CDN/WAF, origin logs, analytics, referrers per config.
10. Anyone holding the link can access within token scope and lifetime.
11. Serving A’s data to B/another tenant.
12. CDN rule overrides or tiered caches may act unexpectedly.
13. Origin auth may work while edge hit still leaks.
14. Cache TTL controls cached objects; logs have separate purposes/retention.
15. No; logs, backups, browser caches, exports, downloaded files may persist.
16. Bot scores, fingerprints, geo inferences, threat classifications.
17. Can identify/profile; must have purpose and limits.
18. Calling AI vendors, analytics, data stores, or logging at edge.
19. Origin is backend location, edge is serving point, footprint is all processing/access sites.
20. POP routing shifts; IP geolocation does not reflect all processing points.
21. Resolvers see client queries; authoritative typically sees resolvers rather than always end IPs.
22. Edge, WAF logs, telemetry providers, remote support, DR, AI/subprocessors.
23. Exporter, other recipient, GDPR scope, and importer country/organisation.
24. No; also modules, destination law, measures, and other conditions.
25. SCCs belong to a specific regime; other laws have different requirements.
26. Effective texts, activities, data, recipients, processing locations, dossiers, and mandatory conditions.
27. Request/response, logs, WAF, edge code, vendors, queues, support, backups/DR.
28. Reduces credentials passing through asset flows and profile mis-caching risk.
29. Do not log raw unless an assessed need exists; avoid exposing secrets/PII.
30. Clients can spoof `X-Forwarded-For` unless trusted proxies are enforced.
31. Yes, must classify by feature and flow.
32. DPA governs processing relationship; cross-border transfers have separate mechanisms.
33. Pre-approve regions, classify routes, or fail-closed for unqualified flows.
34. Loading scripts or sending telemetry to captcha/challenge vendors.
35. Two synthetic accounts/tenants, same route, test hit/miss, varying cookies/authorization.
36. Origin, CDN variants, signed URLs, logs, vendors, backups, downloaded files.
37. Who accesses, where, what data, permissions/tickets/TTL, laws, and evidence.
38. Changing region, TLS/cache, WAF logging, SDK, subprocessors, AI, failover, purpose.
39. Scope impact, investigate data/recipients, incident duties, and retest.
40. No; TLS does not assess purpose, recipients, or retention.
41. Summaries, embeddings, risk scores, labels, or person-linked outputs.
42. No; RACI is purely internal delegation.
43. Bodies may contain health, family, children’s, or third-party info.
44. No; downloaded copies may stay on recipient devices.
45. Halt traffic, revoke keys, purge, handle logs/backups/retention, verify exit.
46. Edge, logs, support, subprocessors, DR may sit elsewhere.
47. Reviewed, decided, deployed, and verified are four distinct steps.
48. Mandatory legal conditions/mechanisms and scope approvals, plus safe runtime tests.
49. IPs, request IDs, cookies, or behaviors can link back to a person.
50. Data maps, roles/contracts, versioned configs, synthetic network/cache/log tests, audit/purge/rights evidence.

## 53. Remember

- **CDNs and intermediary layers can process personal data** from IPs, URLs, cookies, and request bodies to caches, logs, WAFs, and edge compute.
- **Network transit, processing, and legal transfers differ.** Do not treat every international router as a legal transfer, nor call a CDN that decrypts/caches data “mere packet transit.”
- **Origin region does not reflect all processing locations.** Check edge, WAF, telemetry, support, backups, AI, subprocessors, and failover.
- **TLS protects transit yet may terminate at the edge**; protecting content, headers, tokens, and metadata requires defense-in-depth design.
- **Caching is part of data control.** Test cache keys, no-store, signed URLs, purges, and multiple users/tenants rather than trusting configs alone.
- **Privacy by Design starts with minimizing data and recipients.** Limit URLs, cookies, logging, bot signals, retention, and edge functions.
- **Data transfer conditions must be determined under current law**, actual recipients, activities, and regions; do not infer from a DPA/SCC contract or a `region` field.
- **Subject rights, retention, and deletion must span the entire chain**, including caches, queues, logs, backups, vendor copies, and downloaded files.
- **PIA/DPIA, change control, incident response, and synthetic testing** must accompany every major change to TLS/cache/region/WAF/AI or subprocessors.
- **Good evidence distinguishes design, approval, deployment, and verification**, along with unresolved risks and findings.

Closing question: **“If a learner asks which CDNs, WAFs, proxies, and intermediaries their data traversed, where, who could view it, how long it was cached/logged, and how restriction or deletion is verified — can the organization answer using live data-flow evidence rather than merely origin location or vendor promises?”**
